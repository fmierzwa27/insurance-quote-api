#Requires -Version 7.3
# Run from the deployment job after Azure login and docker image load.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$group = 'rg-insurance-quote-api'
$app = 'insurance-quote-api'
$registry = 'acrinsurancequote27'
$repository = "$registry.azurecr.io/$app"

function Get-QuoteAppProperties {
    az containerapp show --resource-group $group --name $app --query properties -o json |
        ConvertFrom-Json
}

# A queued job or a rerun of an old workflow must not replace a newer release.
$head = gh api "repos/$env:GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha
if (-not $head -or $head -cne $env:GITHUB_SHA) {
    throw 'This commit is no longer the head of main. Run the workflow for the latest commit.'
}

$current = Get-QuoteAppProperties
$hostname = $current.configuration.ingress.fqdn
if (-not $hostname -or $env:AZURE_API_URL -ne "https://$hostname") {
    throw 'Set AZURE_API_URL to the HTTPS origin of the target app before deploying.'
}
if ($current.configuration.activeRevisionsMode -ne 'Single') {
    throw 'This deployment expects single revision mode.'
}

# Keep a searchable commit tag in ACR and pin the app to the manifest digest.
$tag = "${repository}:$env:GITHUB_SHA"
az acr login --name $registry
docker tag insurance-quote-api:ci $tag
docker push $tag
$manifest = docker buildx imagetools inspect $tag --format '{{json .Manifest}}' | ConvertFrom-Json
if ($manifest.digest -cnotmatch '^sha256:[0-9a-f]{64}$') {
    throw 'Could not resolve the pushed image digest.'
}
$image = "$repository@$($manifest.digest)"
Write-Output "Deploying $image"
az containerapp update --resource-group $group --name $app --image $image -o none

# While a revision starts, the public URL may still serve the previous image.
$lastStatus = $null
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    $state = Get-QuoteAppProperties
    $imageMatches = $state.template.containers[0].image -ceq $image
    $latest = $state.latestRevisionName
    $ready = $state.latestReadyRevisionName
    $status = "Provisioning=$($state.provisioningState) latest=$latest ready=$ready imageMatches=$imageMatches"
    if ($imageMatches -and $latest -and $state.provisioningState -eq 'Succeeded') {
        if ($ready -eq $latest) {
            Write-Output "Ready revision: $latest"
            return
        }

        # If Azure omits the ready name, verify the revision receiving public traffic.
        if (-not $ready) {
            $revisions = az containerapp revision list --resource-group $group --name $app -o json |
                ConvertFrom-Json
            $revision = $revisions | Where-Object { $_.name -eq $latest }
            $props = $revision.properties
            $status += " running=$($props.runningState) health=$($props.healthState) traffic=$($props.trafficWeight)"
            if ($props.active -and $props.trafficWeight -eq 100 -and
                $props.runningState -in @('Running', 'ScaledToZero') -and
                -not $props.provisioningError -and $props.healthState -ne 'Unhealthy' -and
                $props.template.containers[0].image -ceq $image) {
                Write-Output "Routed revision: $latest ($($props.runningState), 100% traffic). Starting HTTPS smoke checks."
                return
            }
        }
    }
    if ($status -ne $lastStatus) {
        Write-Output $status
        $lastStatus = $status
    }
    if ($state.provisioningState -eq 'Failed') {
        throw 'Azure failed to provision the revision.'
    }
    Start-Sleep -Seconds 5
}
throw "Timed out waiting for the requested image. $lastStatus"

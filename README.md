# Insurance Quote API

[![Tests and Azure deployment](https://github.com/fmierzwa27/insurance-quote-api/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/fmierzwa27/insurance-quote-api/actions/workflows/tests.yml)

`POST /quotes` calculates a fictional annual motor insurance premium in PLN.
FastAPI validates the driver's age, vehicle value, claims history and mileage, then
applies fixed pricing rules using Python's `Decimal`. The API stores no quotes.

[Run locally](#run-locally) | [Docker](#run-with-docker) | [Example request](#try-a-quote) | [Architecture](#architecture) | [Tests](#review-the-tests) | [Test design](#ai-assisted-test-review) | [Load testing](#run-a-local-load-test) | [Azure](#continuous-deployment-to-azure)

## Run locally

Use Python 3.12 or newer and uv. Run these commands in PowerShell from the project root.

```powershell
uv sync
uv run pytest -q
uv run uvicorn app.main:app --reload
```

The first sync needs access to PyPI. Open [Swagger UI](http://127.0.0.1:8000/docs),
expand **POST /quotes**, choose **Try it out**, paste the [example request](#try-a-quote) and
select **Execute**. Stop the server with Ctrl+C.

## Run with Docker

With Docker running in Linux container mode, open PowerShell in the project
root. Build the image, then start a container from it.

```powershell
docker build -t insurance-quote-api:local .
docker run --rm --name quote-api -p 127.0.0.1:8080:8000 insurance-quote-api:local
```

Open [Swagger UI](http://127.0.0.1:8080/docs) or use a second terminal
to check the [example quote](#try-a-quote) over HTTP.

```powershell
uv run --no-project python scripts/check_api.py
```

The [smoke test](#check-a-running-api) runs three cases against port 8080.
Stop the container with Ctrl+C in the first terminal. Docker removes the
stopped container and keeps the image for the next run.

The [Dockerfile](Dockerfile) installs the locked runtime dependencies in
a build stage. The final image runs Uvicorn as an unprivileged user on
port 8000. The port mapping exposes it only on the host's loopback address
at port 8080, leaving the development server on port 8000 available.

## Try a quote

`vehicle_mileage_km` is required. Clients using the previous three-field
request must include the total odometer reading in kilometres or receive HTTP 422.

```json
{
  "driver_age": 24,
  "vehicle_value_pln": 50000,
  "claims_last_3_years": 1,
  "vehicle_mileage_km": 75000
}
```

Expected response (HTTP 200)

```json
{"annual_premium_pln": "1375.00"}
```

All four fields must be JSON integers. Missing or unknown fields, numeric
strings, floats, booleans, nulls and out-of-range values return HTTP 422.

| Field | Minimum | Maximum |
| --- | ---: | ---: |
| `driver_age` | 18 | 100 |
| `vehicle_value_pln` | 1,000 | 1,000,000 |
| `claims_last_3_years` | 0 | 20 |
| `vehicle_mileage_km` | 0 | 1,000,000 |

## Architecture

```mermaid
flowchart TD
    client["Client"] -->|"POST /quotes"| validation{"Valid QuoteRequest?"}
    validation -->|No| error["HTTP 422 - Validation details"]
    validation -->|Yes| route["FastAPI: create_quote"]
    route --> pricing["calculate_premium"]
    pricing -->|Decimal| response["QuoteResponse"]
    response --> success["HTTP 200 - Annual premium in PLN"]
```

FastAPI validates the body against [QuoteRequest](app/quote.py) before calling
[create_quote](app/main.py). Invalid input skips the pricing calculation.
The [pricing function](app/quote.py) has no HTTP dependencies and can be
tested directly. The route formats the result as a string with two decimal places.

### Follow the calculation

1. The example passes validation with age 24, a vehicle worth 50,000 PLN and one claim.
2. The base premium is 2% of the vehicle value, or 1,000 PLN in this example.
3. Drivers under 25 pay a 25% surcharge, bringing the amount to 1,250 PLN.
4. Each claim adds 10% of the age-adjusted amount. One claim brings the total to 1,375 PLN. Two claims would add 20% in total.
5. At 75,000 km the mileage factor is 1.00, so the premium stays at 1,375 PLN.
6. The calculator rounds once to the nearest grosz using `ROUND_HALF_UP`. The response contains `"1375.00"`.

| Total mileage in km (inclusive) | Factor |
| --- | ---: |
| 0–50,000 | 0.95 |
| 50,001–100,000 | 1.00 |
| 100,001–200,000 | 1.10 |
| 200,001–300,000 | 1.15 |
| 300,001–1,000,000 | 1.25 |

Change the age from 24 to 25 while keeping the other inputs fixed. The expected
premium is now 1,100 PLN. Change the age to 17 and check the validation error.

## Check a running API

[The smoke test](scripts/check_api.py) sends three requests to `POST /quotes`.
Each uses a vehicle worth 50,000 PLN with 75,000 km and one claim in the last three years.

| Driver age | HTTP status | Expected result |
| ---: | ---: | --- |
| 24 | 200 | Premium of `"1375.00"` PLN |
| 25 | 200 | Premium of `"1100.00"` PLN |
| 17 | 422 | Minimum age validation error on `driver_age` |

To test the local Uvicorn server, leave it running and open a second PowerShell terminal.

```powershell
uv run --no-project python scripts/check_api.py --base-url http://127.0.0.1:8000
```

For Docker, omit `--base-url` to use port 8080.

To check Azure Container Apps, run these commands in the same PowerShell
session after signing in to Azure CLI. The app must already be deployed.

```powershell
$fqdn = az containerapp show --name insurance-quote-api --resource-group rg-insurance-quote-api --query properties.configuration.ingress.fqdn -o tsv
if ($LASTEXITCODE -ne 0 -or -not $fqdn) { throw "Could not read the deployed hostname" }
uv run --no-project python scripts/check_api.py --base-url "https://$fqdn"
```

The script prints the target and one `PASS` line per case. It retries
connection errors and HTTP 502, 503 or 504 on the first case to allow for
startup. A wrong premium, a wrong validation error or a failed TLS check
immediately ends the run with a nonzero exit code.

To run the same check from GitHub Actions, add a repository variable named
`AZURE_API_URL` under **Settings > Secrets and variables > Actions > Variables**.
Use the HTTPS origin ending in `.azurecontainerapps.io` without a trailing
slash or `/docs`. Once the workflow is on the default branch, select
**Actions > Azure smoke test > Run workflow**. This workflow sends requests
to the public endpoint without Azure credentials. It does not deploy code.

## Continuous integration

The [Tests and Azure deployment workflow](.github/workflows/tests.yml) runs on Ubuntu with Python
3.12 for pushes and pull requests. To reproduce the test steps locally, run
these commands from the project root using Python 3.12.

```powershell
uv sync --locked
uv run --no-sync pytest -q --cov=app --cov-branch --cov-report=term-missing
```

The first command checks that `uv.lock` matches `pyproject.toml` and installs
the locked dependencies. The second runs the tests in that environment.
On GitHub, the workflow also writes a coverage table to the run summary.
FastAPI's TestClient calls the application directly, so the tests run without
a separate Uvicorn process.

The **Docker build and smoke test** job separately builds the image, starts
a container and runs [the HTTP check](scripts/check_api.py) through its
published port. It prints container logs if the check fails. Pull requests
and feature branch pushes finish here.

## Continuous deployment to Azure

A push to `main` in `fmierzwa27/insurance-quote-api` deploys the API after
both CI jobs pass. This includes merging a pull request. Deployments run
one at a time. Only the deployment job can request a GitHub OIDC token.

1. The container job saves the tested image as a GitHub Actions artifact
   named `tested-image` with one day of retention. The deployment job
   loads that image and signs in to Azure.
2. [The deployment script](scripts/deploy.ps1) checks that the commit is
   still at the tip of `main`, the public URL matches the app and the app
   uses single revision mode.
3. The script pushes the image to `acrinsurancequote27.azurecr.io` with the
   Git commit SHA as its tag. It updates the existing `insurance-quote-api`
   app in `rg-insurance-quote-api` using the image's SHA-256 digest.
4. The job runs three [smoke checks](#check-a-running-api) over HTTPS once
   Azure reports the expected image and the latest revision is ready.
   If the ready revision name is empty, the script checks that the latest
   revision is active, uses the expected digest, receives 100% of traffic
   and reports `Running` or `ScaledToZero` without a provisioning error or
   an unhealthy status. The first request can start a scaled-to-zero revision.
   All three checks must still pass.

### GitHub and Azure configuration

The workflow uses the existing Azure resources. Configure the following
values under **Settings > Secrets and variables > Actions**.

| Name | GitHub setting | Value |
| --- | --- | --- |
| `AZURE_CLIENT_ID` | Repository secret | Client ID of `id-github-deploy` |
| `AZURE_TENANT_ID` | Repository secret | Microsoft Entra tenant ID |
| `AZURE_SUBSCRIPTION_ID` | Repository secret | Subscription containing the app |
| `AZURE_API_URL` | Repository variable | HTTPS origin of the app without a trailing slash |

The deployment identity trusts the GitHub OIDC subject for the repository's
`main` branch. It has `AcrPush` on the registry and `Container Apps Contributor`
on the app. The separate runtime identity `id-insurance-quote-api` keeps
`AcrPull` on the registry. The workflow needs no Azure password.

### Verify a release

Open **Actions > Tests and Azure deployment** and select the run for the
merged commit. Check the image digest, the revision name and all
three `PASS` lines. If the artifact has expired, rerun all jobs for the
current head of `main` to build and test a fresh image.

A failed public smoke test marks the run as failed. The new revision may
already be serving traffic. There is no automatic rollback. To restore
a previous release, use its known good digest from a successful run.

```powershell
$digest = Read-Host "Previous image digest including sha256"
if ($digest -cnotmatch '^sha256:[0-9a-f]{64}$') { throw "Invalid digest" }
az containerapp update --name insurance-quote-api --resource-group rg-insurance-quote-api --image "acrinsurancequote27.azurecr.io/insurance-quote-api@$digest" -o none
```

For the first deployment, the original manually pushed image has the tag
`v1`. After restoring a release, run **Azure smoke test** and fix or revert
the change on `main` before the next deployment.

## Review the tests

`tests/test_pricing.py` compares calculated premiums with independently
verified amounts for different ages, vehicle values, claim counts and mileage bands.

`tests/test_quote.py` covers the formula and input validation. It runs with
pytest or with the standard library test runner when Pydantic v2 is installed.

```powershell
uv run python -m unittest discover -s tests -p test_quote.py -v
```

`tests/test_api.py` uses FastAPI's TestClient to check the HTTP status,
response body and location of an invalid field. Run it with `uv run pytest tests/test_api.py -v`.

## Measure test coverage

Use the following commands in PowerShell to measure the application code,
print uncovered line numbers and open the HTML report.

```powershell
uv run pytest -q --cov=app --cov-branch --cov-report=term-missing --cov-report=html
Start-Process .\htmlcov\index.html
```

For comparison, run just the pricing tests and inspect the missing lines.

```powershell
uv run pytest tests/test_pricing.py -q --cov=app --cov-branch --cov-report=term-missing
```

The pricing tests call the calculator directly and leave `app/main.py`
uncovered. Try the opposite experiment with a single HTTP request.

```powershell
uv run pytest tests/test_api.py::test_valid_quote_without_claims -q --cov=app --cov-branch
```

Before mileage pricing was added, this one test executed all 23 statements.
It used a 30-year-old driver and never exercised the young-driver surcharge.
The age condition fits on one line, so the report counted zero branch
destinations. The age 24 and 25 tests still matter because they check
the exact point at which the surcharge stops.

## Run a local load test

The [Locust scenario](locustfile.py) sends the [example request](#try-a-quote) to `POST /quotes`.
Each virtual user waits 100 ms after each response. A request fails if it
times out, returns a status other than 200 or returns anything other than
the expected JSON object. The client timeout is five seconds.

Start a single Uvicorn worker in a separate PowerShell terminal. Port 8001
keeps the benchmark separate from the development server on port 8000.

```powershell
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1 --no-access-log
```

In the project directory, use a second terminal to compare two short runs.

```powershell
New-Item -ItemType Directory -Force -Path locust-reports | Out-Null
foreach ($users in 1, 5) {
    uv run locust --headless -u $users -r $users -t 20s --only-summary --csv "locust-reports/quotes-$users" --html "locust-reports/quotes-$users.html"
    if ($LASTEXITCODE -ne 0) { throw "Load test failed for $users users" }
}
Start-Process .\locust-reports\quotes-5.html
```

For live charts, run `uv run locust --web-host 127.0.0.1` and open
[Locust](http://127.0.0.1:8089). Keep the target at `http://127.0.0.1:8001`.
Stop both processes with Ctrl+C when finished.

Compare the failure count, requests per second and 95th percentile response
time. The pause between requests limits each user to at most ten requests
per second. These short runs include startup effects and share the same
machine for the client and server. They measure response times at a given
load and do not establish maximum capacity.

### Local results

The measurements below predate the required mileage field. The current
scenario uses 75,000 km and expects the same premium.

The local runs used Windows, Python 3.12.14, Locust 2.48.0 and one Uvicorn
worker. To repeat the longer run in the Locust dashboard, set the target
to 20 users, the spawn rate to 2 users per second and the run time to 60s.

| Target users | Time limit | Requests | Failures | Mean requests/s | Median | P95 | P99 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 s | 181 | 0 | 9.46 | 2 ms | 3 ms | 24 ms |
| 5 | 20 s | 880 | 0 | 45.67 | 5 ms | 6 ms | 9 ms |
| 20 | 60 s | 9,788 | 0 | 162.94 | 8 ms | 13 ms | 20 ms |

The 20-user run averaged 162.94 requests/s including ramp-up. Once all 20
users were active, throughput stayed near 175 requests/s. The mean response
time was 8.61 ms and the slowest response took 88 ms. All 9,788 requests
returned HTTP 200 and the expected premium of 1,375.00 PLN.

P95 rose from 6 ms to 13 ms between the 5-user and 20-user runs. The runs
differed in duration and ramp-up, so repeat them with matching settings
before drawing conclusions about scaling.

### Native Uvicorn and Docker Desktop

Two separate 60-second runs used the same Locust scenario on one Windows
machine. Each run ramped up to 20 users at 2 users per second. Both server
configurations used one Uvicorn worker with access logging enabled.

| Server | Requests | Failures | Mean requests/s | Median | P95 | P99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Native Uvicorn | 9,747 | 0 | 163.49 | 8 ms | 14 ms | 23 ms |
| Docker Desktop | 9,461 | 0 | 159.94 | 11 ms | 19 ms | 25 ms |

The Docker run handled 2.2% fewer requests per second and had a 5 ms
higher P95. One run per configuration cannot isolate the effect of Docker
from normal variation between runs.

To repeat the comparison, start the [container](#run-with-docker) and
run this command in a second PowerShell terminal.

```powershell
uv run locust --headless --host http://127.0.0.1:8080 -u 20 -r 2 -t 60s --only-summary
```

Stop the container and start the native server with access logging enabled.

```powershell
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1
```

Repeat the Locust command in the second terminal, changing only the target
port from `8080` to `8001`.

## AI-assisted test review

Codex drafted the initial tests. An early rounding test used a vehicle worth
1,001 PLN, age 24 and one claim. Both the correct and faulty implementations
returned 27.53 PLN. A vehicle worth 1,003 PLN separates the two outcomes.

| Calculation | Intermediate amount | Final amount |
| --- | ---: | ---: |
| Round only at the end | 25.075 × 1.10 = 27.5825 | 27.58 PLN |
| Round after the age surcharge as well | 25.08 × 1.10 = 27.588 | 27.59 PLN |

Four temporary changes were tested separately against the pricing tests in memory.
Each change triggered a failing test. The changes are absent from the source.

| Temporary change | Test that caught it |
| --- | --- |
| Apply the surcharge at age 25 | `test_age_25_pays_base_rate` |
| Add the two surcharges instead of multiplying the factors | `test_age_and_claims_factors_multiply` |
| Round before applying the claims factor | `test_rounding_happens_after_both_factors` |
| Round ties to even | `test_half_grosz_rounds_up` |

For a hands-on review, change `< 25` to `<= 25`, predict which cases will fail,
run the tests, then restore `< 25` and rerun them.

### Can the API lose grosze without failing a test?

Both original HTTP success cases expected whole PLN amounts. An in-memory
patch truncated the premium to whole PLN just before the route formatted
the response. All 14 existing API tests still passed.

Codex proposed changing the vehicle value from 50,000 to 50,001 PLN.
The reviewer verified the expected premium independently. For a 30-year-old
driver with no claims, each PLN of vehicle value costs two grosze, giving
100,002 grosze in total. The accepted test, `test_premium_preserves_grosze`,
checks for HTTP 200 and the exact JSON value `"1000.02"`.

| API implementation | Returned premium | API test results after adding the case |
| --- | --- | --- |
| Truncated to whole PLN in memory | `"1000.00"` | 14 passed, only the new test failed |
| Original | `"1000.02"` | 15 passed |

### Does a high vehicle value test the upper limit?

The reviewer flagged a gap in the proposed 900,000 PLN case. It yielded the
correct premium of 18,000 PLN even when the maximum was off by one PLN in
either direction. The model tests already covered the limit. Two new HTTP
cases check what clients receive at the boundary, with age 30 and no claims.

| Vehicle value | Expected response | In-memory change caught by this case |
| --- | --- | --- |
| 1,000,000 PLN | HTTP 200 with `"20000.00"` | Lowering the maximum to 999,999 PLN returned 422 |
| 1,000,001 PLN | HTTP 422 with `less_than_equal` on `vehicle_value_pln` | Raising the maximum to 1,000,001 PLN returned 200 |

Each change failed exactly one of the 17 API tests. All 17 passed with the
original limit.

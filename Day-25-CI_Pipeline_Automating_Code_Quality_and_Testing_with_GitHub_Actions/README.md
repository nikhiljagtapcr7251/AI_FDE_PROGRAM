# Day 25: GitHub Actions Continuous Integration

This folder demonstrates a small GitHub Actions CI pipeline for a FastAPI
application. It shows how a pull request or push can automatically run lint,
format, test, dependency, and build checks before merge.

## Concepts demonstrated

| Concept | Implementation |
| --- | --- |
| Continuous integration | `.github/workflows/ci.yml` on push and pull request |
| Pull request validation | `pull_request` workflow trigger |
| Python setup | `actions/setup-python` with Python 3.12 |
| Code linting | Ruff `check` |
| Formatting validation | Ruff `format --check` |
| Automated testing | Pytest and FastAPI `TestClient` |
| Dependency security | `pip-audit` against `requirements.txt` |
| Build validation | Install dependencies and import `app.main.app` |
| Quality gate | `ci-success` job depends on every required job |
| Controlled failure | Opt-in failing pytest test |

## Repository workflow

The workflow is at [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml).
GitHub runs it for pull requests and pushes to `main`.

```mermaid
flowchart LR
    A[Developer pushes a commit or opens a pull request] --> B[GitHub detects ci.yml]
    B --> C[Create isolated Ubuntu runner]
    C --> D[Checkout the repository]
    D --> E[Install Python 3.12]
    E --> F[Install project dependencies]
    F --> G[Lint job]
    F --> H[Pytest job]
    F --> I[pip-audit job]
    F --> J[Build/import job]
    G --> K{CI quality gate}
    H --> K
    I --> K
    J --> K
    K -->|Every required result is success| L[Green merge status]
    K -->|Any required result fails| M[Red merge status]
```

The workflow has separate lint, test, dependency-audit, and build jobs. The
`ci-success` quality-gate job fails if any required job is unsuccessful.

## What this application does

The FastAPI app is only a small subject for CI. It does not use RAG, an external
model, or a database.

```mermaid
flowchart LR
    User[Browser or API client] -->|GET /health| Health[Health endpoint]
    User -->|POST /classify with JSON text| FastAPI[FastAPI route]
    FastAPI --> Pydantic[Pydantic validates text]
    Pydantic --> Words[Compare words with positive terms]
    Words --> Label[Return positive or neutral]
    Label --> User
    Health --> User
```

Example request:

```json
{"text":"This is great"}
```

Example response:

```json
{"text":"This is great","label":"positive"}
```

The terms `good`, `great`, `excellent`, `love`, and `helpful` produce the
`positive` label. Other text produces `neutral`.

## Step-by-step flow: run locally

### 1. Open the project

```powershell
Set-Location 'C:\AI Engineer Program - Servion\AI_FDE_PROGRAM\Day-25-CI_Pipeline_Automating_Code_Quality_and_Testing_with_GitHub_Actions'
```

### 2. Create and activate an environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install required tools

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pip install pip-audit
```

### 4. Run the same checks as CI

```powershell
ruff check .
ruff format --check .
pytest -v
pip-audit -r requirements.txt --progress-spinner off
python -c "from app.main import app; assert app.title"
```

| Command | What it proves | Pass result |
| --- | --- | --- |
| `ruff check .` | Finds lint and import issues | `All checks passed` |
| `ruff format --check .` | Confirms formatting | Files already formatted |
| `pytest -v` | Runs API behavior tests | 4 passed, 1 skipped by default |
| `pip-audit ...` | Checks dependency advisories | No known vulnerabilities |
| `python -c ...` | Confirms FastAPI imports | Exit status 0 |

### Troubleshooting `ModuleNotFoundError: No module named 'app'`

The project config now sets `pythonpath = ["."]` in `pyproject.toml`. This makes
`app/main.py` importable when pytest runs the project folder, when GitHub Actions
uses a console executable, or when pytest is launched from this directory.

Run pytest from the Day-25 folder:

```powershell
Set-Location 'C:\AI Engineer Program - Servion\AI_FDE_PROGRAM\Day-25-CI_Pipeline_Automating_Code_Quality_and_Testing_with_GitHub_Actions'
.\.venv\Scripts\pytest.exe -v
```

Both plain `pytest -v` and `python -m pytest -v` are now valid. If the error
reappears, confirm that `app/__init__.py` exists and that the terminal directory
is the Day-25 folder.

### 5. Start the API manually

```powershell
uvicorn app.main:app --reload
```

Open Swagger at <http://127.0.0.1:8000/docs> and health at
<http://127.0.0.1:8000/health>.

### 6. Try the API

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'

Invoke-RestMethod `
  -Uri 'http://127.0.0.1:8000/classify' `
  -Method Post `
  -ContentType 'application/json' `
  -Body '{"text":"This is great"}'
```

## Controlled failure demonstration

The test suite includes one opt-in test that intentionally fails. Normal CI
does not enable it, so the normal suite remains green.

Run the controlled failure locally:

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:CI_FAILURE_DEMO = '1'
pytest -v tests/test_app.py -k controlled_ci_failure
Remove-Item Env:CI_FAILURE_DEMO
Remove-Item Env:PYTHONPATH
```

Or use the small runner script:

```powershell
python scripts/run_ci_failure_demo.py
```

The script should exit with a failing pytest status and print
`Controlled CI failure: the code regression was detected`. This proves that a
test failure is reported instead of silently passing.

To demonstrate it through GitHub:

1. Create a branch.
2. Add or change a normal test assertion so it returns a false result.
3. Open a pull request.
4. Confirm the **Pytest API tests** check is red.
5. Revert or fix the assertion.
6. Push the fix and confirm the workflow becomes green.

Do not enable `CI_FAILURE_DEMO` in the normal GitHub workflow. It exists only
for a deliberate local demonstration.

## Step-by-step flow: GitHub Actions

### 1. Push the workflow

Ensure `.github/workflows/ci.yml` is committed and pushed to GitHub.

### 2. Create or update a pull request

Create a branch, commit a source change, and open a pull request against `main`.
The `pull_request` trigger starts the workflow. Pushing a later commit to the
same branch starts the workflow again.

You can also start it manually:

1. Open the repository on GitHub.
2. Select **Actions**.
3. Select **Day 25 - FastAPI CI**.
4. Select **Run workflow**.

### 3. Follow the workflow

Open the pull request checks or the **Actions** run. It creates four independent
work jobs and one final quality gate:

```mermaid
flowchart TD
    Start[Workflow starts] --> Checkout[Checkout + Python setup]
    Checkout --> Jobs[Four independent CI jobs]
    Jobs --> L[Lint and format]
    Jobs --> T[Pytest API tests]
    Jobs --> A[Dependency audit]
    Jobs --> B[Build and import]
    L --> Gate{CI quality gate}
    T --> Gate
    A --> Gate
    B --> Gate
    Gate -->|All success| Green[Required status green]
    Gate -->|Any failure| Red[Required status red]
```

### 4. Read each result

| Job | It runs | A red result means |
| --- | --- | --- |
| Lint and format | Ruff lint and format checks | Source quality or formatting must be fixed |
| Pytest API tests | `tests/test_app.py` | An API behavior or test assertion is broken |
| Dependency audit | `pip-audit -r requirements.txt` | A dependency has an advisory or audit execution failed |
| Build and import | Install dependencies and import the app | Installation or startup validation failed |
| CI quality gate | Evaluates all required job results | One or more required jobs failed |

### 5. Demonstrate red and green

1. Create a branch.
2. Change `test_positive_classification` to expect the wrong label.
3. Commit and push the change.
4. Open or update a pull request.
5. Confirm **Pytest API tests** becomes red.
6. Fix the assertion and push again.
7. Confirm **Pytest API tests** becomes green.

## Pull request and quality-gate setup

In GitHub repository settings:

1. Open **Settings**.
2. Open **Branches**.
3. Add or edit a branch protection rule for `main`.
4. Enable **Require a pull request before merging**.
5. Enable **Require status checks to pass before merging**.
6. Search for and require:
   - `Lint and format`
   - `Pytest API tests`
   - `Dependency audit`
   - `Build and import validation`
   - `CI quality gate`
7. Optionally enable **Require branches to be up to date**.
8. Do not enable admin overrides unless a documented break-glass process exists.

At this point GitHub will block merge while a required check is red.

## CI execution evidence

For a successful learning deliverable, capture:

- The pull request number and changed files.
- A GitHub Actions run URL.
- Green status for lint, test, audit, build, and quality gate.
- The pytest count and result.
- The pip-audit result and installed dependency set.
- A screenshot or log excerpt showing the controlled failure and its later fix.

The repository should not store secrets or screenshots containing credentials.
Store only public run URLs, summaries, and sanitized logs.

## Dependency vulnerability policy

`pip-audit` can fail for a currently known vulnerable package in the resolved
dependency set. The intended workflow behavior is:

- A clean audit: the dependency job passes.
- A finding: review the package and advisory.
- Fix: upgrade or replace the dependency, update the lock or requirement
  constraints, rerun CI, and document why a temporary exception is safe.
- Do not silently suppress vulnerabilities unless the team has an approved
  exception process.

This POC uses version ranges rather than a lock file. For stricter repeatability,
pin and review resolved versions in a future production implementation.

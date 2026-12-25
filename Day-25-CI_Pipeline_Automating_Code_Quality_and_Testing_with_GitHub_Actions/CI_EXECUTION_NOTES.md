# Day 25 CI execution notes

## Local validation on 2026-12-25

The POC was validated locally with Python 3.12:

| Check | Result |
| --- | --- |
| Ruff lint | Passed |
| Ruff format check | Passed |
| Pytest normal suite | 4 passed, 1 controlled-failure test skipped |
| Build/import | FastAPI app imported successfully |
| pip-audit | No known vulnerabilities found |
| Controlled-failure demo | Red pytest result as expected; exit status 1 |
| Docker build and smoke test | Image built; `/health` returned `{"status":"ok"}` |
| Plain pytest executable | 4 passed, 1 controlled-failure test skipped |

## Short interpretation

- Ruff is the code-quality gate.
- Pytest is the behavioral regression gate.
- pip-audit is the dependency security gate.
- Import validation checks that dependencies install and the application module loads.
- The quality gate is the final status used to summarize the whole workflow.
- A skipped controlled-failure test is normal. It is opt-in only.
- A red controlled-failure run is expected; it proves pytest can detect and report
  a regression.

The controlled failure produced:

```text
AssertionError: Controlled CI failure: the code regression was detected
assert 1 == 2
```

## GitHub evidence to capture

After pushing this workflow, open a pull request and record:

1. Pull request URL.
2. GitHub Actions run URL.
3. Status of `Lint and format`.
4. Status of `Pytest API tests`.
5. Status of `Dependency audit`.
6. Status of `Build and import validation`.
7. Status of `CI quality gate`.
8. The pytest summary and pip-audit summary.

Do not add API keys or secrets to this file. Use the public run URL and sanitized
output only.

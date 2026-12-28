# Day 28 — End-to-End Validation: Testing & QA for AI Applications

This project performs formal **End-to-End Validation, Security Testing, Response Quality Evaluation, Defect Resolution, and Regression Testing** against the [Day-27 CXone Implementation Assistant](../Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution/README.md).

## Validation Workflow

```mermaid
flowchart LR
    P1[1. Baseline Probe<br/>probe_before_fixes.json] --> D[2. Defect Log<br/>DEF-01..DEF-06]
    D --> F[3. Fix Critical/High/Med<br/>Defects in Day-27]
    F --> P2[4. Post-Fix Probe<br/>12/12 PASSED]
    P2 --> V[5. Day-28 QA Suite<br/>Acceptance, Functional, Negative,<br/>Security & Response Quality]
    V --> R[6. Day-27 Regression<br/>20/20 PASSED]
    R --> S[7. Consolidated Report<br/>TEST_SUMMARY.md & Readiness]
```

## Quick Start (Windows PowerShell)

From the repository root using the shared `.venv312` environment:

```powershell
Set-Location 'Day-28–End-to-End_Validation_Testing_and_QA_for_AI_Applications'

# Run the reproducible 12-check defect & security probe
..\.venv312\Scripts\python.exe scripts\run_defect_probe.py

# Run the full Day-28 QA validation suite
..\.venv312\Scripts\python.exe -m unittest discover -s tests -v
```

To re-run the Day-27 regression suite:

```powershell
Set-Location '..\Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution'
..\.venv312\Scripts\python.exe -m unittest discover -s tests -v
```

## Deliverables Map

| Deliverable | File |
| --- | --- |
| Acceptance Scenarios (`ACC-01`..`ACC-05`) | [data/acceptance_scenarios.json](data/acceptance_scenarios.json), [tests/test_acceptance_scenarios.py](tests/test_acceptance_scenarios.py) |
| Functional & Negative Tests | [tests/test_functional_and_negative.py](tests/test_functional_and_negative.py) |
| Security & Guardrails Tests | [tests/test_security_and_guardrails.py](tests/test_security_and_guardrails.py) |
| AI Response Quality & Groundedness Tests | [tests/test_response_quality.py](tests/test_response_quality.py) |
| Reproducible Defect Probe Script | [scripts/run_defect_probe.py](scripts/run_defect_probe.py) |
| Before/After Probe Evidence | [reports/probe_before_fixes.json](reports/probe_before_fixes.json), [reports/probe_after_fixes.json](reports/probe_after_fixes.json) |
| Defect Log & Resolution Evidence | [docs/DEFECT_LOG.md](docs/DEFECT_LOG.md) |
| Known Limitations & Roadmap | [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) |
| Consolidated Validation Summary | [docs/TEST_SUMMARY.md](docs/TEST_SUMMARY.md) |
| GitHub Actions CI Workflow | [.github/workflows/day28-ci.yml](../.github/workflows/day28-ci.yml) |

## All 10 Hands-On Steps Covered

1. **Acceptance Scenarios:** 5 realistic CXone scenarios in `data/acceptance_scenarios.json`
2. **Functional Testing:** Session lifecycle, RAG CRUD, orchestration, approval transitions
3. **Negative Testing:** Blank/missing/extra fields (`422`), invalid upload `source_id` (`422`), empty/unsupported files (`400`), off-topic/stop-word queries, missing IDs (`404`), invalid state decisions (`409`)
4. **Security Testing:** Injection across context + structured lists, paraphrased jailbreaks, indirect upload injection, card/API-key redaction, SQLi safety, MCP allowlist & RBAC denial, disabled prod fault injection
5. **Regression Testing:** Re-ran full Day-27 integration suite (`20/20` passed)
6. **Response Quality:** 100% grounded citation verification, zero untrusted source leaks, completeness, compliance coverage, no duplicate SSO entries
7. **Defect Identification:** 6 real defects logged with severity, repro steps, expected vs. actual results
8. **Critical Defect Resolution:** Fixed all 6 defects directly in Day-27 (`app/errors.py`, `app/graph.py`, `app/main.py`, `app/synthesizer.py`)
9. **Limitations Documentation:** Honest production-readiness gap analysis in `docs/KNOWN_LIMITATIONS.md`
10. **Test Summary:** Consolidated readiness report in `docs/TEST_SUMMARY.md`

# Local runbook

## Prerequisites

- Windows PowerShell
- Python 3.12
- Optional: Docker Desktop (not required)

The local API has no LLM, CXone, or external service dependency. It uses
illustrative local knowledge and an in-memory proposal store.

## Install and start

From the repository root:

```powershell
Set-Location 'Day-26–System_Design-Architecting_ Enterprise-Ready_AI_Solutions'
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8026
```

Open <http://127.0.0.1:8026/docs>. Keep the app bound to `127.0.0.1`; there is
no authentication in this demonstration.

## Try a complete flow

In a second PowerShell window:

```powershell
$base = 'http://127.0.0.1:8026'
$request = @{
    business_context = 'A retail support center wants to improve call routing.'
    goals = @('Route billing questions to billing specialists', 'Reduce transfers')
    channels = @('voice')
    constraints = @('Keep the current CRM')
    systems = @('CRM')
    requirements = @('Support business-hours routing')
} | ConvertTo-Json -Depth 4

$draft = Invoke-RestMethod `
    -Uri "$base/design" `
    -Method Post `
    -ContentType 'application/json' `
    -Body $request

$draft | ConvertTo-Json -Depth 8
$proposalId = $draft.proposal_id

Invoke-RestMethod -Uri "$base/design/$proposalId"

$decision = @{
    decision = 'approved'
    reviewer = 'architect@example.test'
    comment = 'Reviewed as a learning example; no CXone action is triggered.'
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$base/design/$proposalId/decision" `
    -Method Post `
    -ContentType 'application/json' `
    -Body $decision
```

The response's source IDs refer to the sample corpus at
`data/knowledge_base.json`. The decision changes the stored status only.

## Run tests

From the project directory:

```powershell
pytest -v
```

The tests cover health, draft creation, retrieval references, validation,
proposal lookup, approval/rejection state, and unknown proposal IDs.

## Stop

Stop Uvicorn with `Ctrl+C`. The proposal store is intentionally volatile; the
data disappears when the process exits.

## Troubleshooting

- **Port 8026 is already in use:** start with `--port 8027` and use that URL.
- **`No module named app`:** run pytest and Uvicorn from the Day-26 folder.
- **Proposal ID returns 404 after restart:** expected; the POC uses memory, not
  durable storage.
- **Expected actual CXone behavior:** not part of this POC. Implement only
  against approved product documentation, tenant authorization, and a reviewed
  integration contract.

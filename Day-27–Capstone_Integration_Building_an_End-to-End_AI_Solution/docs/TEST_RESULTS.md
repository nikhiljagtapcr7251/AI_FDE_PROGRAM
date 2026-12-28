# End-to-End Integration Test Results

Executed locally on `2026-12-28` using `.venv312\Scripts\python.exe` (Python 3.12.10, FastAPI 0.165.2, LangGraph 1.3.1, MCP 1.30.0).

## 1. Test Suite Summary

Command:

```powershell
..\.venv312\Scripts\python.exe -m unittest discover -s tests -v
```

Result: **20 / 20 passed (`OK`) in 41.072s** (0 failures, 0 errors, 0 deprecation warnings).

| Test Module | Test Case | Status |
| --- | --- | --- |
| `test_intake_and_schemas` | `test_health_and_contract_summary` | PASS |
| `test_intake_and_schemas` | `test_workflow_mermaid_diagram` | PASS |
| `test_intake_and_schemas` | `test_requirement_intake_extraction_and_classification` | PASS |
| `test_intake_and_schemas` | `test_invalid_extra_field_returns_uniform_error_contract` | PASS |
| `test_intake_and_schemas` | `test_intake_blocks_prompt_injection` | PASS |
| `test_intake_and_schemas` | `test_intake_redacts_card_pattern_warning` | PASS |
| `test_rag_pipeline` | `test_list_and_search_excludes_untrusted_documents` | PASS |
| `test_rag_pipeline` | `test_document_add_search_and_delete_lifecycle` | PASS |
| `test_rag_pipeline` | `test_document_file_upload_txt` | PASS |
| `test_rag_pipeline` | `test_document_upload_rejects_unsupported_extension` | PASS |
| `test_mcp_integration` | `test_live_mcp_server_lists_expected_tools` | PASS |
| `test_mcp_integration` | `test_live_mcp_checklist_and_boundary_calls` | PASS |
| `test_mcp_integration` | `test_mcp_permission_policy_denies_unknown_and_unauthorized_tools` | PASS |
| `test_mcp_integration` | `test_mcp_outage_falls_back_gracefully` | PASS |
| `test_e2e_workflow` | `test_ui_root_serves_html` | PASS |
| `test_e2e_workflow` | `test_scenario_1_retail_end_to_end_and_human_approval` | PASS |
| `test_e2e_workflow` | `test_scenario_2_healthcare_hipaa_omnichannel` | PASS |
| `test_e2e_workflow` | `test_scenario_3_multiturn_session_context_accumulation` | PASS |
| `test_e2e_workflow` | `test_scenario_4_clarification_loop_then_refinement` | PASS |
| `test_e2e_workflow` | `test_fault_injection_fallbacks_and_guardrails` | PASS |

## 2. Automated End-to-End Demo Verification

Command:

```powershell
..\.venv312\Scripts\python.exe scripts\run_demo.py
```

Artifact generated: `reports/latest_integration_demo.json`

| Demo Scenario | Status | Citations | Checklist Items | MCP Calls | Fallback Used | Highlight |
| --- | --- | --- | --- | --- | --- | --- |
| `retail-voice-crm` | `draft` → `approved` | 4 | 11 | 3/3 `ok` | `false` | Human review gate recorded approval |
| `healthcare-hipaa-omnichannel` | `draft` | 4 | 12 | 3/3 `ok` | `false` | Classified `regulated` with HIPAA controls |
| `finserv-pci-multiturn` | `draft` | 4 | 12 | 3/3 `ok` | `false` | Turn 2 merged `chat` + `ServiceNow` while keeping `voice`, `email`, `PCI-DSS` |
| `clarification-vague-brief` | `needs_clarification` | 0 | 0 | skipped | `false` | Conditional edge routed to `clarification_node` |
| `X-Demo-Fault: mcp` | `degraded` | — | 3 (fallback) | fallback | `true` | Graceful degradation without crashing API |
| Prompt injection attempt | `blocked` | 0 | 0 | skipped | `true` | Blocked in `guardrail_check` → `safe_fallback` |

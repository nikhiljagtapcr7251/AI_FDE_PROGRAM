# Demo Readiness Checklist, Plan B & Q&A Prep

## T-Minus 15 Minutes Preflight Checklist

- [ ] Confirm Ollama is running: `Invoke-RestMethod http://127.0.0.1:11434/api/tags`
- [ ] Confirm both models exist locally: `ollama list` → `gemma4:latest` and `embeddinggemma:latest`
- [ ] Run live rehearsal (populates `data/demo_live.db` + warms both models in memory + caches 768-dim vectors):
  ```powershell
  ..\.venv312\Scripts\python.exe scripts\run_live_rehearsal.py
  ```
- [ ] Launch live FastAPI server + Web UI:
  ```powershell
  .\scripts\start_live_demo.ps1
  ```
- [ ] Open 3 browser tabs side-by-side:
  1. `Day-29/presentation/DEMO_DECK.html` *(press `F` for fullscreen)*
  2. `http://127.0.0.1:8027/` *(verify header shows `API OK • RAG: ollama` and `MCP: available (4 tools)`)*
  3. `http://127.0.0.1:8027/docs` *(Swagger UI backup)*
- [ ] Verify fonts/zoom at 110–125% for screen sharing; close unrelated notifications.

## Plan B Fallback Cues

| Risk During Live Demo | Immediate Recovery |
| --- | --- |
| Ollama model cold-load delay | Pre-warm with `run_live_rehearsal.py`; narrate the LangGraph trace while `gemma4:latest` generates |
| Ollama stops or becomes unreachable | The app **automatically** degrades to `local` TF-IDF + `local_fallback` summary and keeps running — call it out as live resilience proof! |
| MCP server subprocess hiccup | Click into pre-populated sessions already stored in `data/demo_live.db`, or highlight the `fallback_used=true` resilience path |
| Browser tab refresh | Session history & approvals reload cleanly from `data/demo_live.db` |

## Anticipated Q&A (Crisp Answers)

1. **Why local Ollama instead of OpenAI/Groq?**  
   Zero per-token cost, zero customer-data egress during discovery demos, full offline privacy — and `LLM_PROVIDER=groq|openai` is a single `.env` switch when cloud models are approved.
2. **How do you prevent hallucinations in recommendations?**  
   Retrieved docs are strictly trusted & versioned, citations are validated against retrieved `source_ids` in `quality_validator`, off-topic queries return `0` matches, and `human_approval_required=True` blocks unreviewed actions.
3. **Can the AI modify a real CXone tenant?**  
   No. Approval records status in SQLite only. Any future write adapter must sit behind separate OAuth credentials, plan-hash verification, idempotency keys, and change-advisory approval.
4. **What's the biggest gap before enterprise production?**  
   Enterprise OIDC/SSO with server-side RBAC (replacing caller-supplied reviewer/role), PostgreSQL + persistent checkpointer, ML-based prompt-injection defense, and pooled Streamable HTTP MCP transport.
5. **What broke during testing that you fixed?**  
   Day 28 adversarial probing found 6 real defects — most critically `DEF-01` (prompt injection hidden in structured list fields) and `DEF-03` (HTTP `500` on invalid multipart upload `source_id`). All 6 are fixed and guarded by regression tests.

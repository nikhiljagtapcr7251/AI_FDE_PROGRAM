# AI Forward Deployed Engineer (FDE) Program

A hands-on learning repository for building, integrating, evaluating, securing,
and deploying AI applications. The material progresses from Python and APIs to
RAG, agents, and production-minded delivery.

This repository is a collection of learning exercises and small projects, not
one application. Each `Day-*` folder is an independent lesson or proof of
concept. Some exercises evolve over time, so use the README inside a project
folder for its exact setup and run instructions.

## What is a Forward Deployed Engineer?

A Forward Deployed Engineer works close to customers and users to turn real
operational problems into working technical solutions. The work typically
combines software engineering with discovery, integration, deployment,
iteration, and clear communication.

For AI projects, that can mean understanding a team's workflow and data,
prototyping an API or assistant, connecting it to existing systems, measuring
whether it helps, and improving it until it is safe and dependable enough to
use. The title and responsibilities vary between organizations; this program
teaches transferable engineering practices rather than preparing for one
employer's specific interview or stack.

## Learning outcomes

By working through the projects, you will practice how to:

- Build Python services and REST APIs with input validation and tests.
- Connect applications to LLMs and return structured outputs.
- Build retrieval-augmented generation (RAG) systems over documents and data.
- Create tool-using and multi-agent workflows, including human approval paths.
- Evaluate quality and catch regressions instead of relying only on demos.
- Add security boundaries, permissions, guardrails, and failure handling.
- Trace and debug AI workflows, package APIs, and run them in containers.
- Explain technical trade-offs and connect implementation choices to a user
  workflow and measurable outcome.

## 30-day roadmap

The sequence builds from foundations toward production-minded AI applications.
Follow the days in order when learning the material for the first time; use the
links to jump directly to a topic.

### Phase 1: Engineering and LLM foundations (Days 1–6)

| Day | Topic | What you practice |
| --- | --- | --- |
| 1 | [Getting started for FDE](<Day-1-Getting_Started_For_FDE/>) | Set up tools and understand the program workflow. |
| 2 | [Python basics and essentials](<Day-2-Python_Basics_AND_Essentials/>) | Refresh the Python needed for the later API and AI projects. |
| 3 | [FastAPI and testing](<Day-3-FAST_API_AND_TESTING/>) | Build a CRUD REST API with validation, SQLModel, JWT auth, pytest, and Docker. |
| 4 | [Introduction to LLMs](<Day-4-Introduction_to_Large_Language_Models_LLMs/>) | Learn tokens, transformers, prompting, model types, limits, and responsible use. |
| 5 | [LLM connectors and structured outputs](<Day-5-LLM_Connector-Structured_LLM_Outputs_Hands-on-Demo/>) | Connect Python applications to LLMs and work with structured responses. |
| 6 | [Context engineering for AI agents](<Day-6-Context Engineering_for_AI_Agents/>) | Organize instructions, context, and information supplied to an agent. |

### Phase 2: Retrieval and RAG (Days 7–11)

| Day | Topic | What you practice |
| --- | --- | --- |
| 7 | [Document upload and RAG ingestion](<Day-7-Build a RAG Ingestion Pipeline _ Document Upload to Vector Database 1/>) | Upload PDFs, extract and chunk text, create embeddings, and retrieve sources. |
| 8 | [Vector embeddings and FAISS search](<Day-8_Vector embeddings_Search_FAISS/>) | Encode text and perform nearest-neighbor vector search. |
| 9 | [RAG pipeline](<Day-9-RAG_Pipeline_Retrieval_Augmented_Generation/>) | Connect retrieval with grounded answer generation. |
| 10 | [RAG evaluation with RAGAS](<Day-10-Evaluating_RAG_with_RAGAS/>) | Evaluate retrieval and generated answers with a repeatable dataset. |
| 11 | [RAG hardening and production readiness](<Day-11%E2%80%93RAG_Hardening_Production_Readiness/>) | Improve ingestion, retrieval, and operational behavior beyond a happy-path demo. |

### Phase 3: Agents, tools, and orchestration (Days 12–19)

| Day | Topic | What you practice |
| --- | --- | --- |
| 12 | [Agent foundations](<Day-12-Agent_foundations/>) | Understand agent loops, tools, state, and bounded action. |
| 13 | [LangGraph basics](<Day-13%E2%80%93LangGraph_Basics-State_Nodes_Edges_Conditional_Routing/>) | Model workflows as state, nodes, edges, and conditional routes. |
| 14 | [LangGraph interrupts](<Day-14-LangGraph_Interrupt_fun/>) | Pause a workflow and introduce human-in-the-loop control. |
| 15 | [MCP fundamentals](<Day-15%E2%80%93MCP_Fundamentals_Model_Context_Protocol/>) | Learn the Model Context Protocol and its client/server concepts. |
| 16 | [MCP tool integration](<Day-16%E2%80%93MCP_Tool_Integration-Building_MCP_Servers_with_Python/>) | Expose tools through a Python MCP server and connect a client. |
| 17 | [Multi-agent framework comparison](<Day-17%E2%80%93Multi-Agent_Collaboration-CrewAI_vs_LangGraph/>) | Compare orchestration patterns across several agent frameworks. |
| 18 | [Integrated multi-agent workflows](<Day-18%E2%80%93Agent_Orchestration-Building_Integrated_Multi-Agent_Workflows/>) | Compose agents and tools into a coordinated workflow. |
| 19 | [Tracing and observability](<Day-19%E2%80%93Tracing_Observability-Monitoring_and_Debugging_AI_Agents/>) | Inspect runs, trace behavior, and debug agent applications. |

### Phase 4: Evaluation, safety, reliability, CI, and delivery (Days 20–30)

| Day | Topic | What you practice |
| --- | --- | --- |
| 20 | [Evaluation and regression testing](<Day-20%E2%80%93Evaluation-Regression-Testing_AI_Agents_and_RAG_Pipelines/>) | Evaluate RAG and agent behavior and detect regressions. |
| 21 | [AI security](<Day-21%E2%80%93AI_Security-Securing_LLMs_and_AI_Agent_Applications/>) | Explore security boundaries and test AI application risks. |
| 22 | [Guardrails and permissions](<Day-22%E2%80%93Guardrails -Permissions-Building_Secure_and_Controlled_AI_Agents/>) | Enforce allowed actions, authorization, approvals, and audit behavior. |
| 23 | [Agent reliability](<Day-23%E2%80%93Reliability-Building_Resilient_Production-Ready_AI_Agents/>) | Practice resilient behavior and production-minded failure handling. |
| 24 | [Docker packaging](<Day-24%E2%80%93Docker_Packaging-Containerizing_AI_Applications_for_Deployment/>) | Package an API as a container and run it with Docker Compose. |
| 25 | [GitHub Actions CI](<Day-25-CI_Pipeline_Automating_Code_Quality_and_Testing_with_GitHub_Actions/>) | Automate linting, pytest, dependency audit, build validation, and quality gates. |
| 26 | [System design for enterprise AI](<Day-26%E2%80%93System_Design-Architecting_%20Enterprise-Ready_AI_Solutions/>) | Design a CXone implementation assistant with HLD/LLD, human approval, threat model, cost/latency analysis, and project-specific GitHub Actions validation. |
| 27 | [Capstone integration](<Day-27%E2%80%93Capstone_Integration_Building_an_End-to-End_AI_Solution/>) | Build an end-to-end CXone implementation assistant integrating FastAPI, trust-aware RAG, stateful LangGraph orchestration, stdio MCP tools, SQLite sessions, Web UI, guardrails, fallbacks, tests, and GitHub Actions CI. |
| 28 | [End-to-end validation and QA](<Day-28%E2%80%93End-to-End_Validation_Testing_and_QA_for_AI_Applications/>) | Validate the capstone across acceptance, functional, negative, security, AI response quality, and regression suites; log and fix 6 real defects and document release readiness. |
| 29 | [Demo preparation and business value](<Day-29%E2%80%93Demo_Preparation_Showcasing_AI_Solutions_and_Business_Value/>) | Prepare an 8–10 minute live capstone demo using real local Ollama (`gemma4:latest` + `embeddinggemma:latest`), persistent SQLite DB, stdio MCP, interactive 12-slide deck, real latency benchmarks, and business value narrative. |
| 30 | [Final capstone: Enterprise CXone AI Assistant](<Day-30%E2%80%93Final_Capstone_Enterprise_CXone_AI_Assistant/>) | Standalone single-project culmination unifying every concept from Days 1–29: FastAPI, optional API-key auth, Ollama LLM & 768-dim dense RAG, golden eval suite, LangGraph, stdio MCP, circuit breaker, observability metrics, guardrails, Docker, CI, Web UI, and step-by-step local demo guide. |

## How this connects to today's applied-AI work

Job titles and hiring requirements change, and there is no single definition of
an FDE role. A useful market-oriented preparation is to show that you can take
an AI feature through the whole delivery loop:

1. **Understand the problem:** identify the user, workflow, data, constraints,
   success measure, and what should happen when the system is uncertain.
2. **Integrate real systems:** build APIs, connect enterprise data and tools,
   handle identity and permissions, and make data boundaries explicit.
3. **Choose the right AI pattern:** use prompting, structured outputs, RAG, or
   an agent only where it fits the problem.
4. **Prove behavior:** create evaluation cases, test failures and edge cases,
   and track quality, latency, and cost.
5. **Operate responsibly:** add observability, security controls, human
   approval where needed, and clear recovery behavior.
6. **Deliver and communicate:** deploy a usable solution, explain trade-offs,
   gather feedback, and make the result maintainable by the customer or team.

The curriculum covers many of these engineering pieces. The tool names are
examples; learn the underlying ideas because frameworks and model providers
change. The projects are learning POCs, not a claim that every example is
production-ready.

## Suggested next steps beyond the 30 days

To turn the exercises into a stronger portfolio or a more complete delivery
skill set, extend one project with:

- **A customer-style capstone:** choose a real workflow, define a success
  metric, document assumptions, and demo the outcome to a stakeholder.
- **Production data practices:** use PostgreSQL, schema migrations, data
  retention, and a managed vector store where appropriate.
- **Cloud delivery:** deploy behind HTTPS with CI/CD, managed secrets,
  environment separation, infrastructure-as-code, and rollback steps.
- **Operations:** add traces, dashboards, alerts, rate limits, and budgets for
  tokens, latency, and external services.
- **Enterprise access:** explore OIDC/SSO, tenant isolation, role-based access,
  and auditable user actions.
- **Quality and safety:** maintain a versioned evaluation set, set release
  thresholds, and test prompt injection, misuse, and degraded dependencies.
- **Adoption:** add a simple user interface, collect feedback safely, and
  document support and handover procedures.

These are recommended extensions, not existing day folders unless a project
specifically implements them.

## How to use this repository

1. Open the relevant `Day-*` folder and read its README before installing
   packages or running code.
2. Follow that project's Python version, environment, `.env`, model, and API
   key instructions. Some projects require local Ollama models or provider
   credentials; others run without external services.
3. Run the tests or validation command provided by the project.
4. Change one behavior, add a focused test, and record what you learned.
5. Keep credentials in local `.env` files; do not commit secrets.

For the repository-wide Python environment on Windows, the original shared
setup is:

```powershell
.\.venv312\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
```

Some projects use isolated environments and their own `requirements.txt`.
Prefer the project-specific instructions when available; dependencies for one
day may conflict with another day's stack.

## Selected project entry points

- [Day 3 FastAPI POC](<Day-3-FAST_API_AND_TESTING/>) - a compact end-to-end
  API example with a [step-by-step usage guide](<Day-3-FAST_API_AND_TESTING/USAGE_GUIDE.md>).
- [Day 7 PDF RAG API](<Day-7-Build a RAG Ingestion Pipeline _ Document Upload to Vector Database 1/>).
- [Day 17 multi-agent comparison](<Day-17%E2%80%93Multi-Agent_Collaboration-CrewAI_vs_LangGraph/>).
- [Day 20 RAG evaluation](<Day-20%E2%80%93Evaluation-Regression-Testing_AI_Agents_and_RAG_Pipelines/>).
- [Day 21 AI security POC](<Day-21%E2%80%93AI_Security-Securing_LLMs_and_AI_Agent_Applications/>).
- [Day 24 Docker packaging POC](<Day-24%E2%80%93Docker_Packaging-Containerizing_AI_Applications_for_Deployment/>).
- [Day 25 GitHub Actions CI POC](<Day-25-CI_Pipeline_Automating_Code_Quality_and_Testing_with_GitHub_Actions/>).
- [Day 26 system-design assistant](<Day-26%E2%80%93System_Design-Architecting_%20Enterprise-Ready_AI_Solutions/>) - architecture documents and an offline FastAPI POC, validated by the [Day-26 GitHub Actions workflow](<.github/workflows/day26-ci.yml>).
- [Day 27 capstone integration](<Day-27%E2%80%93Capstone_Integration_Building_an_End-to-End_AI_Solution/>) - end-to-end CXone implementation assistant uniting FastAPI, trust-aware RAG, LangGraph, stdio MCP tools, SQLite sessions, Web UI, guardrails, fallbacks, and integration tests, validated by the [Day-27 GitHub Actions workflow](<.github/workflows/day27-ci.yml>).
- [Day 28 end-to-end validation and QA](<Day-28%E2%80%93End-to-End_Validation_Testing_and_QA_for_AI_Applications/>) - acceptance, functional, negative, security, response-quality, and regression validation against Day 27, with defect log, before/after probe evidence, limitations, and [Day-28 GitHub Actions workflow](<.github/workflows/day28-ci.yml>).
- [Day 29 demo preparation](<Day-29%E2%80%93Demo_Preparation_Showcasing_AI_Solutions_and_Business_Value/>) - live showcase package wired to local Ollama (`gemma4:latest` + `embeddinggemma:latest`), persistent SQLite DB, and stdio MCP, with interactive 12-slide deck, 8–10 min script, real latency metrics, and [Day-29 GitHub Actions workflow](<.github/workflows/day29-ci.yml>).
- [Day 30 final capstone](<Day-30%E2%80%93Final_Capstone_Enterprise_CXone_AI_Assistant/>) - 100% standalone unified project combining Days 1–29 with optional API-key auth, live golden evaluation suite, circuit breaker, metrics dashboard, `OBS-02` fix, Docker Compose, slide deck, and [Day-30 GitHub Actions workflow](<.github/workflows/day30-ci.yml>).

## Reference documentation

- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [SQLModel documentation](https://sqlmodel.tiangolo.com/)
- [Docker documentation](https://docs.docker.com/)
- [OpenTelemetry documentation](https://opentelemetry.io/docs/)
- [OWASP GenAI Security Project](https://genai.owasp.org/)

## Scope and expectations

This is a hands-on learning portfolio, not a formal certification or a promise
of employment. AI systems require domain review, data protection, and ongoing
evaluation; a successful local demo alone does not establish production
readiness.

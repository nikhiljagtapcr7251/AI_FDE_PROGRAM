# 🤝 Multi-Agent Framework Comparison

**The same multi-agent use case, implemented four times** — in LangGraph, CrewAI,
AutoGen (AG2), and the OpenAI Agents SDK — so you can *feel* the difference
between the frameworks instead of just reading about it.

## The use case: AI Stock Research Team

Give it a ticker (e.g. `NVDA`) and four specialist agents produce an
investment brief using **live data**:

| Agent | Job | Powered by |
|---|---|---|
| 📊 **Market Data Agent** | Quote, profile, financials, analyst recs | [Finnhub](https://finnhub.io) |
| 📰 **News Researcher** | Recent news + sentiment | [Tavily](https://tavily.com) |
| 🔍 **Analyst** | Bull/bear synthesis with concrete numbers | GPT-5 |
| ✍️ **Report Writer** | Polished markdown investment brief | GPT-5 |

Every framework runs the *identical* team with the *identical* tools
(`common/tools.py`) and the *identical* model (**GPT-5**). The only thing that
changes is the **orchestration style** — which is exactly what you want to
compare.

## The four implementations

| File | Framework | Native pattern showcased |
|---|---|---|
| `langgraph_agent.py` | **LangGraph** | Stateful graph: typed shared state, **parallel fan-out/fan-in**, explicit edges |
| `crewai_agent.py` | **CrewAI** | Role-based crew: role/goal/backstory agents, task `context` piping, `kickoff()` |
| `autogen_agent.py` | **AutoGen (AG2)** | Group chat: LLM-selected speakers, caller/executor tool split, conversation-driven flow |
| `openai_agent.py` | **OpenAI Agents SDK** | Minimal primitives: **agents-as-tools** + **handoff**, streamed run events |

### Observed on identical runs (GPT-5, same task)

| | OpenAI SDK | LangGraph | AutoGen | CrewAI |
|---|---|---|---|---|
| Wall-clock time* | ~40 s | ~60 s | ~170 s | ~180 s |
| Why | Few, focused LLM calls | Parallel branches + direct tool calls | Conversation rounds add turns | ReAct loops per task add calls |

\* Indicative single-run timings from this machine — expect variance.
The point isn't "fastest wins": it's that **architecture choices show up as
latency and cost**, and each framework makes different trade-offs.

## Quick start

Requires **Python 3.10–3.13** (3.14 is not yet supported by CrewAI/AG2).

```bash
# 1. Create a virtual environment (uv shown; plain venv works too)
uv venv --python 3.13 .venv
source .venv/bin/activate

# 2. Install all four frameworks
uv pip install -r requirements.txt

# 3. Add your API keys
cp .env.example .env   # then edit .env
```

You need three keys (all have free tiers):
[OpenAI](https://platform.openai.com/api-keys) ·
[Tavily](https://app.tavily.com) ·
[Finnhub](https://finnhub.io/dashboard)

### CLI — color-coded terminal runs

```bash
python langgraph_agent.py NVDA     # LangGraph
python crewai_agent.py AAPL        # CrewAI
python autogen_agent.py TSLA       # AutoGen (AG2)
python openai_agent.py AMD         # OpenAI Agents SDK
```

Each run prints a color-coded timeline — one color per agent, consistent
across all four frameworks — followed by the final brief rendered as markdown.

The default model is **`gpt-5-mini`** (GPT-5 family quality at a fraction of
the cost). To run any demo on the full model, override per run:

```bash
DEMO_MODEL=gpt-5 python langgraph_agent.py NVDA
```

### Web UI — watch the agents work live

```bash
python webui/server.py             # open http://localhost:8000
```

Pick a framework card, pick a ticker, hit **Run ▶** and watch the agent
events stream in live (Server-Sent Events), ending with the rendered brief.

## Project layout

```
├── langgraph_agent.py    # framework demo 1 — each is a runnable CLI
├── crewai_agent.py       # framework demo 2
├── autogen_agent.py      # framework demo 3
├── openai_agent.py       # framework demo 4
├── common/
│   ├── config.py         # .env loading + key validation
│   ├── tools.py          # THE shared tools (Finnhub + Tavily) all demos use
│   └── console.py        # rich CLI rendering + the shared event protocol
├── webui/
│   ├── server.py         # FastAPI server — streams pipeline events over SSE
│   └── static/index.html # single-file dashboard frontend
├── requirements.txt
└── .env.example
```

### The trick that keeps it fair (and small)

Every framework file exposes one function:

```python
run_pipeline(ticker: str, emit: Callable[[dict], None]) -> str
```

`emit(event)` fires small dict events (`agent_start`, `tool_call`,
`agent_done`, `final_report`, …). The CLI renders them as rich panels; the
web server forwards the *same* events to the browser. One pipeline, two
front-ends, zero duplication.

## When to use which framework (short version)

- **LangGraph** — complex/conditional flows, checkpoints & replay,
  human-in-the-loop, production systems that must be debuggable.
- **CrewAI** — fastest path from idea to working team; content/research
  pipelines; teams who think in roles, not graphs.
- **AutoGen (AG2)** — dynamic problems where the path isn't known upfront;
  code-execution loops; conversational human+AI collaboration.
- **OpenAI Agents SDK** — smallest abstraction that's production-ready;
  triage/handoff patterns; you're all-in on the OpenAI ecosystem.

Each framework file's docstring goes deeper, and the code comments explain
*why* each framework looks the way it does.

## Notes

- **Model**: defaults to `gpt-5-mini`; set `DEMO_MODEL=gpt-5` (or any GPT-5
  family model) to upgrade. GPT-5 models are reasoning models — they reject
  custom `temperature`, and where the framework allows it we request *low*
  reasoning effort to keep demo runs fast and cheap.
- **Cost**: one full run makes multiple LLM calls (CrewAI/AutoGen make the
  most). On `gpt-5-mini` a run costs a fraction of a cent to ~a cent; on
  full `gpt-5`, a few cents. The benchmark timings in the table above were
  measured on full `gpt-5`.
- Reports are generated by an LLM from live data — **not financial advice**.
# Day 18: Agent Orchestration

Four small examples demonstrate ReAct tool use, reflection, specialist
routing, and supervisor/worker orchestration. They use a local Ollama model;
the weather function in the ReAct example is mock data.

## Setup on Windows

From the repository root, open PowerShell and run:

```powershell
Set-Location 'Day-18–Agent_Orchestration-Building_Integrated_Multi-Agent_Workflows'
..\.venv312\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
ollama list
```

The default model is `gemma4:latest`, which should appear in `ollama list`.
If Ollama is not running, start it in a separate terminal with `ollama serve`.
If the model is not installed, pull it with `ollama pull gemma4:latest`.

No API key is required. To select a different local model, create `.env` from
`.env.example` and set `OLLAMA_MODEL` to a model already installed in Ollama.
The `.env` file is ignored by Git.

## Run an example

Run these commands from the Day 18 project directory:

```powershell
python -m agent_building.react_agent
python -m agent_building.reflection_agent
python -m agent_building.router_agent
python -m agent_building.supervisor_multiagent_langgraph
```

Use `--help` on any example to see its optional query argument. Inference
runs locally; response time depends on the selected model and your hardware.

# LLM-Connectors-Structured_LLM-Outputs

## Shared Python environment

The repository-wide dependencies are listed in [`requirements.txt`](requirements.txt). On Windows, use the existing Python 3.12 environment from the repository root:

```powershell
.\.venv312\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

In VS Code, select `.venv312\Scripts\python.exe` as the workspace interpreter so repository scripts use the shared environment.

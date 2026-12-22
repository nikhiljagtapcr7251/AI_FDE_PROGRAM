# Day 22: Guardrails and Permissions for AI Agents

A dependency-free Python POC showing how to put a permission check between an
agent and its tools. Roles have different capabilities, some actions require
human approval, and a destructive action is denied by policy. Input limits and
a minimal audit trail demonstrate additional guardrails.

The tools only return local demo text. **No email is sent, no records are
changed, and no external service is contacted.** This example focuses on the
permission boundary, not on connecting an LLM. In a real agent, model-selected
tool calls should pass through the same trusted application-side checks.

## Permission examples

| Role | Read policy | Create draft | Send notice | Delete record |
|---|---:|---:|---:|---:|
| `viewer` | Allow | Deny | Deny | Deny |
| `assistant` | Allow | Allow | Deny | Deny |
| `operator` | Allow | Allow | Human approval | Deny |

The role is set by the application when creating the guarded agent; a tool call
cannot choose or upgrade its own role. The human approval callback is supplied
by the host application rather than by the agent. `send_notice` is still only
simulated, even after approval.

## Run on Windows

No third-party packages are required. From PowerShell:

```powershell
Set-Location 'Day-22–Guardrails -Permissions-Building_Secure_and_Controlled_AI_Agents'
python .\permission_demo.py
```

The demo shows allow and deny decisions, then asks whether to approve one
simulated notice. Enter `y` to approve it or press Enter to reject it.

Run the unit tests with:

```powershell
python -m unittest -v
```

## Design note

This is a teaching example, not a production authorization system. Production
agents should derive roles from authenticated server-side identity, enforce
least privilege at each tool boundary, validate tool arguments, require
independent human approval for consequential actions, and protect audit data.

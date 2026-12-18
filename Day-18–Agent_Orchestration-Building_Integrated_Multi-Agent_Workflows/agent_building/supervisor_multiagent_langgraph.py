"""Supervisor multi-agent (LangGraph): a coordinator agent
decides at every step which worker to call next, or to FINISH.
Workers append output to the shared message log.

This is where LangGraph earns its weight: state, conditional edges,
and message accumulation get verbose to hand-code.
"""
import json
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END

from agent_building.config import chat

MAX_ITERATIONS = 8

workers = {
    "researcher": "You are a researcher. Gather facts succinctly.",
    "analyst":    "You are an analyst. Identify patterns and trade-offs.",
    "writer":     "You are a writer. Produce final, polished prose.",
}


class State(TypedDict):
    query:      str
    messages:   List[Dict[str, Any]]
    next:       str
    iterations: int


# ---- Supervisor: decides which worker to run next ----
def supervisor_node(state: State) -> dict:
    history = "\n".join(f"[{m['role']}] {m['content']}" for m in state["messages"])
    decision_prompt = (
        f"Task: {state['query']}\n"
        f"Workers: {list(workers.keys())}.\n"
        "Use researcher first, then analyst, then writer. Choose FINISH "
        "after the writer has completed the task.\n"
        f"Conversation:\n{history}\n\n"
        'Respond with one JSON object like {"next": "researcher"}. '
        'The value must be a worker name or "FINISH".'
    )
    resp = chat(
        [{"role": "system", "content": decision_prompt}],
        json_mode=True,
    )
    decision = json.loads(resp.message.content or "{}")
    next_worker = decision.get("next")
    if next_worker != "FINISH" and next_worker not in workers:
        raise ValueError(f"Supervisor selected an unknown worker: {next_worker!r}")
    return {"next": next_worker, "iterations": state["iterations"] + 1}


# ---- Workers: do their part, append to messages, return to supervisor ----
def make_worker(name: str, prompt: str):
    def worker_node(state: State) -> dict:
        history = "\n".join(
            f"[{message['role']}] {message['content']}"
            for message in state["messages"]
        )
        resp = chat([
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f"Task: {state['query']}\n\nConversation so far:\n{history}",
                },
            ])
        new_msg = {"role": name, "content": resp.message.content or ""}
        return {"messages": state["messages"] + [new_msg]}
    return worker_node


# ---- Build the graph ----
graph = StateGraph(State)
graph.add_node("supervisor", supervisor_node)
for name, prompt in workers.items():
    graph.add_node(name, make_worker(name, prompt))

# Supervisor branches to a worker, or to END
def route(state: State) -> str:
    if state["next"] == "FINISH" or state["iterations"] >= MAX_ITERATIONS:
        return END
    return state["next"]

graph.add_conditional_edges(
    "supervisor", route,
    {**{n: n for n in workers}, END: END},
)
# Every worker loops back to the supervisor
for name in workers:
    graph.add_edge(name, "supervisor")

graph.set_entry_point("supervisor")
app = graph.compile()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the supervisor workflow.")
    parser.add_argument(
        "query",
        nargs="*",
        help="Task for the team (defaults to a short AI-agent research task).",
    )
    args = parser.parse_args()
    query = " ".join(args.query) or (
        "Research how AI agents are used in software development and summarize "
        "the main benefits and risks."
    )
    result = app.invoke({
        "query": query,
        "messages": [{"role": "user", "content": query}],
        "next": "",
        "iterations": 0,
    })
    worker_messages = [
        message for message in result["messages"]
        if message["role"] in workers
    ]
    if not worker_messages:
        raise RuntimeError("The supervisor finished without running a worker.")
    print(worker_messages[-1]["content"])


if __name__ == "__main__":
    main()
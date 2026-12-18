"""Reflection (LangGraph): generator produces a draft,
critic reviews it. If approved, ship. Otherwise the critique feeds
back to the generator for another pass. Caps at max_iterations.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END

from agent_building.config import chat

MAX_ITERS = 2
DEFAULT_QUERY = "Write an executive summary on AI agent infrastructure."


class State(TypedDict):
    query:     str
    draft:     str
    critique:  str
    iteration: int
    approved:  bool


# ---- Generator: produces or revises the draft ----
def generator_node(state: State) -> dict:
    if state["draft"] and state["critique"]:
        user_msg = (
            f"Original task: {state['query']}\n\n"
            f"Previous draft:\n{state['draft']}\n\n"
            f"Critic feedback to address:\n{state['critique']}\n\n"
            f"Produce a revised draft."
        )
    else:
        user_msg = state["query"]

    resp = chat([
            {
                "role": "system",
                "content": "You are a technical writer. Keep the draft under 150 words.",
            },
            {"role": "user",   "content": user_msg},
        ], num_predict=256)
    return {
        "draft":     resp.message.content or "",
        "iteration": state["iteration"] + 1,
    }


# ---- Critic: APPROVED or list of changes ----
def critic_node(state: State) -> dict:
    resp = chat([
            {"role": "system", "content":
                "You are a strict editor. Respond exactly 'APPROVED' if the draft "
                "is good; otherwise give at most three brief, actionable changes."},
            {"role": "user", "content": f"Draft:\n{state['draft']}"},
        ], num_predict=48)
    critique = resp.message.content or ""
    return {
        "critique": critique,
        "approved": critique.strip().upper().startswith("APPROVED"),
    }


# ---- Loop until approved or max_iters ----
def should_continue(state: State) -> str:
    if state["approved"] or state["iteration"] >= MAX_ITERS:
        return END
    return "generator"


# ---- Build the graph: generator -> critic -> (loop back or end) ----
graph = StateGraph(State)
graph.add_node("generator", generator_node)
graph.add_node("critic",    critic_node)
graph.set_entry_point("generator")
graph.add_edge("generator", "critic")
graph.add_conditional_edges(
    "critic", should_continue,
    {"generator": "generator", END: END},
)

app = graph.compile()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the reflection workflow.")
    parser.add_argument("query", nargs="*", help="Task for the writer.")
    args = parser.parse_args()
    query = " ".join(args.query) or DEFAULT_QUERY
    result = app.invoke({
        "query": query,
        "draft": "",
        "critique": "",
        "iteration": 0,
        "approved": False,
    })
    print(result["draft"])


if __name__ == "__main__":
    main()
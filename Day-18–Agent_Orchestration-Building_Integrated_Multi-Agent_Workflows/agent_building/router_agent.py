"""Router multi-agent: a classifier picks one specialist
agent, that specialist answers. No looping, no back-and-forth.

The router decision is itself an LLM call returning structured JSON.
"""
import json

from agent_building.config import chat


# Specialists, each with a focused system prompt
specialists = {
    "mathematician": "You are a mathematician. Show work step-by-step.",
    "writer":        "You are a creative writer. Polished prose.",
    "coder":         "You are a senior Python engineer. Clean code, brief comments.",
}


def router_agent(router_prompt: str, query: str) -> str:
    # Step 1: classify -> pick a specialist
    routing_system = (
        router_prompt
        + f"\n\nAvailable specialists: {', '.join(specialists.keys())}.\n"
        + 'Respond with JSON: {"specialist": "<name>", "reason": "..."}'
    )
    routing_resp = chat([
            {"role": "system", "content": routing_system},
            {"role": "user",   "content": query},
        ], json_mode=True)
    decision = json.loads(routing_resp.message.content or "{}")
    chosen = decision.get("specialist")
    if chosen not in specialists:
        raise ValueError(f"Router selected an unknown specialist: {chosen!r}")

    # Step 2: specialist answers
    specialist_resp = chat([
            {"role": "system", "content": specialists[chosen]},
            {"role": "user",   "content": query},
        ])
    return specialist_resp.message.content or ""


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the specialist router.")
    parser.add_argument("query", nargs="*", help="Question to route.")
    args = parser.parse_args()
    query = " ".join(args.query) or "Write a haiku about gradient descent."
    print(router_agent("You are a router. Classify and dispatch.", query))


if __name__ == "__main__":
    main()
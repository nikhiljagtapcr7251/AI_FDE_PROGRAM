"""
autogen_agent.py — AI Stock Research Team, built with AutoGen (AG2).
====================================================================

THE FRAMEWORK IN ONE SENTENCE
    AutoGen models a multi-agent system as a CONVERSATION: agents talk in
    a group chat, a manager picks who speaks next, and tools are executed
    by a "user proxy" agent — the flow EMERGES from the dialogue instead
    of being hard-coded.

WHAT THIS DEMO SHOWCASES (AutoGen's signature strengths)
    * GroupChat with LLM-driven ("auto") speaker selection
    * The caller/executor split: assistant agents SUGGEST tool calls,
      the User Proxy EXECUTES them — a clean security boundary
    * Constrained speaker transitions — rails that keep an emergent
      conversation on track (a very real production trick)
    * Conversation-based termination ("TERMINATE" keyword)

THE PIPELINE (identical use case in all four framework files)

                 ┌────────── 💬 Group Chat ──────────┐
      👤 User Proxy ⇄ 📊 Market Data ⇄ 📰 News ⇄ 🔍 Analyst ⇄ ✍️ Writer
                 └── manager picks the next speaker ──┘

    The order is not hard-coded — the GroupChatManager reads the
    conversation and decides who talks next (within allowed transitions).

WHEN TO PICK AUTOGEN
    Dynamic problem-solving where the path isn't known upfront, code
    execution / debugging loops, human-in-the-loop chats. Trade-off:
    emergent flows are less predictable — you trade control for
    flexibility (and should add rails, as shown here).

RUN IT
    python autogen_agent.py NVDA
"""

import autogen
from autogen.io.base import IOStream

from common import tools as data
from common.config import MODEL, OPENAI_API_KEY
from common.console import run_cli

# ---------------------------------------------------------------------------
# 1. LLM CONFIG — one config shared by every agent AND the chat manager
# ---------------------------------------------------------------------------
# NOTE: GPT-5 is a reasoning model and rejects custom `temperature`, so we
# deliberately leave it out (AG2 only sends parameters you specify).
llm_config = {
    "config_list": [{"model": MODEL, "api_key": OPENAI_API_KEY}],
    "timeout": 300,
}

# OpenAI requires function/agent names to match [a-zA-Z0-9_-]+, so agents
# use underscore names internally; we map them back for display.
DISPLAY_NAMES = {
    "User_Proxy": "User Proxy",
    "Market_Data_Agent": "Market Data Agent",
    "News_Researcher": "News Researcher",
    "Analyst": "Analyst",
    "Report_Writer": "Report Writer",
    "chat_manager": "Orchestrator",
}


class _SilentIOStream:
    """AG2 prints its own conversation log to stdout. We silence it and
    render the conversation ourselves via the shared event protocol, so
    the CLI and the web UI both get clean, consistent output."""

    def print(self, *objects, sep=" ", end="\n", flush=False) -> None:
        pass

    def send(self, message) -> None:
        pass

    def input(self, prompt="", *, password=False) -> str:
        return ""


# ---------------------------------------------------------------------------
# 2. THE AGENTS — chat participants with system messages, not graph nodes
# ---------------------------------------------------------------------------

def build_group_chat(ticker: str, emit):
    # The User Proxy is AutoGen's hallmark: it stands in for the human,
    # EXECUTES the tools other agents suggest, and ends the chat when it
    # sees the termination keyword.
    user_proxy = autogen.UserProxyAgent(
        name="User_Proxy",
        human_input_mode="NEVER",         # fully autonomous demo (try "ALWAYS"!)
        code_execution_config=False,      # we use function tools, not code blocks
        is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
        default_auto_reply="Continue with the next step of the research.",
    )

    market_data_agent = autogen.AssistantAgent(
        name="Market_Data_Agent",
        system_message=(
            f"You are the Market Data Agent. Call ALL FOUR of your tools for "
            f"{ticker} (quote, profile, financials, recommendations), then post "
            f"one structured summary of the numbers. Do not analyze — just "
            f"report the data accurately."
        ),
        llm_config=llm_config,
    )

    news_researcher = autogen.AssistantAgent(
        name="News_Researcher",
        system_message=(
            f"You are the News Researcher. Use your search tool to find recent "
            f"news about {ticker}, then post 5-7 bullet takeaways ending with "
            f"one line: 'Overall news sentiment: positive/neutral/negative'."
        ),
        llm_config=llm_config,
    )

    analyst = autogen.AssistantAgent(
        name="Analyst",
        system_message=(
            "You are the Analyst. Once market data AND news are in the "
            "conversation, synthesize them: three key insights, top-3 bull "
            "points, top-3 bear points, one-line stance with conviction. "
            "Cite concrete numbers from the conversation."
        ),
        llm_config=llm_config,
    )

    report_writer = autogen.AssistantAgent(
        name="Report_Writer",
        system_message=(
            f"You are the Report Writer. Turn the Analyst's work into a "
            f"concise markdown investment brief (~400 words) on {ticker} with "
            f"sections: ## Snapshot, ## Recent News, ## Bull vs Bear, "
            f"## Bottom Line, ending with a one-line 'not financial advice' "
            f"disclaimer. Then, on a new final line, write TERMINATE."
        ),
        llm_config=llm_config,
    )

    # --- Tools: the caller/executor split --------------------------------
    # Each assistant may SUGGEST these calls; only the User Proxy EXECUTES
    # them. This split is how AutoGen sandboxes side effects.
    for func, description in [
        (data.get_stock_quote, "Get the real-time stock quote for a ticker."),
        (data.get_company_profile, "Get the company profile for a ticker."),
        (data.get_basic_financials, "Get key financial metrics for a ticker."),
        (data.get_analyst_recommendations, "Get analyst recommendation trends for a ticker."),
    ]:
        autogen.register_function(
            func, caller=market_data_agent, executor=user_proxy,
            description=description,
        )
    autogen.register_function(
        data.search_stock_news, caller=news_researcher, executor=user_proxy,
        description="Search the web for recent news with a focused query.",
    )

    # --- Live progress events ---------------------------------------------
    # AG2 lets us hook every outgoing message — perfect for streaming the
    # conversation to the CLI/web UI as it happens.
    def make_send_hook(agent_name):
        def hook(sender, message, recipient, silent):
            content = message.get("content") if isinstance(message, dict) else message
            tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
            if tool_calls:
                for tc in tool_calls:
                    emit({"type": "tool_call",
                          "agent": DISPLAY_NAMES.get(agent_name, agent_name),
                          "tool": tc["function"]["name"],
                          "args": tc["function"].get("arguments", "")})
            elif content and str(content).strip():
                emit({"type": "message",
                      "agent": DISPLAY_NAMES.get(agent_name, agent_name),
                      "text": str(content)})
            return message  # hooks may transform the message; we just observe

        return hook

    agents = [user_proxy, market_data_agent, news_researcher, analyst, report_writer]
    for agent in agents:
        agent.register_hook("process_message_before_send", make_send_hook(agent.name))

    # --- The group chat with RAILS ----------------------------------------
    # Speaker selection is "auto" (an LLM decides who talks next), but we
    # constrain the allowed transitions so the emergent conversation cannot
    # wander — the practical middle ground between chaos and a fixed graph.
    transitions = {
        user_proxy:        [market_data_agent, news_researcher],
        market_data_agent: [user_proxy, news_researcher],   # proxy runs its tools
        news_researcher:   [user_proxy, analyst],           # proxy runs its tool
        analyst:           [report_writer],
        report_writer:     [user_proxy],                    # proxy sees TERMINATE
    }

    groupchat = autogen.GroupChat(
        agents=agents,
        messages=[],
        max_round=20,                              # hard safety cap
        speaker_selection_method="auto",           # LLM-driven routing
        allowed_or_disallowed_speaker_transitions=transitions,
        speaker_transitions_type="allowed",
    )

    manager = autogen.GroupChatManager(
        groupchat=groupchat,
        llm_config=llm_config,
        is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
    )
    return user_proxy, report_writer, groupchat, manager


def run_pipeline(ticker: str, emit) -> str:
    """Shared entry point used by both the CLI and the web UI."""
    user_proxy, _report_writer, groupchat, manager = build_group_chat(ticker, emit)

    emit({"type": "agent_start", "agent": "Orchestrator",
          "task": "group chat started — manager will pick speakers dynamically"})

    # Silence AG2's own console printing for this run (thread-local), since
    # our event hooks already stream the conversation.
    with IOStream.set_default(_SilentIOStream()):
        user_proxy.initiate_chat(
            manager,
            message=(
                f"Team, research the stock {ticker} and produce an investment "
                f"brief. Market_Data_Agent gathers data, News_Researcher finds "
                f"news, Analyst synthesizes, Report_Writer writes the brief."
            ),
        )

    # The final report = last substantive message from the Report Writer.
    report = next(
        (m["content"].replace("TERMINATE", "").strip()
         for m in reversed(groupchat.messages)
         if m.get("name") == "Report_Writer" and m.get("content")),
        "No report produced — the conversation ended early.",
    )
    emit({"type": "final_report", "report": report})
    return report


if __name__ == "__main__":
    run_cli(
        framework="AutoGen (AG2)",
        pattern="Group chat — LLM-selected speakers with constrained transitions",
        run_pipeline=run_pipeline,
    )
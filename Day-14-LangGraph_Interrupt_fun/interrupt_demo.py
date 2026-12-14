from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command, interrupt


def human_node(state: MessagesState) -> dict:
    last_message = state["messages"][-1]
    answer = interrupt(
        f"What should I say in response to: {last_message.content}"
    )
    return {"messages": [AIMessage(content=str(answer))]}


builder = StateGraph(MessagesState)
builder.add_node("human_node", human_node)
builder.add_edge(START, "human_node")
builder.add_edge("human_node", END)

graph = builder.compile(checkpointer=MemorySaver())


def main() -> None:
    thread_config = {"configurable": {"thread_id": "interrupt-demo"}}
    initial_state = {
        "messages": [HumanMessage(content="Hi! How are you?")]
    }

    graph.invoke(initial_state, config=thread_config)

    snapshot = graph.get_state(thread_config)
    pending_interrupts = [
        interrupt_info
        for task in snapshot.tasks
        for interrupt_info in task.interrupts
    ]
    if not pending_interrupts:
        raise RuntimeError("The graph did not pause for human input.")

    print("Graph paused:")
    for interrupt_info in pending_interrupts:
        print(interrupt_info.value)

    human_response = input("Your response: ").strip()
    if not human_response:
        raise ValueError("Enter a response to resume the graph.")

    final_state = graph.invoke(
        Command(resume=human_response),
        config=thread_config,
    )

    print("\nFinal messages:")
    for message in final_state["messages"]:
        print(f"{message.type}: {message.content}")


if __name__ == "__main__":
    main()

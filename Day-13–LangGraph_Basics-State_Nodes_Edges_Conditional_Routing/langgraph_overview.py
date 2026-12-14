# Import TypeDict
from typing import TypedDict

# Define State
class State(TypedDict):
  text: str
  steps: int

# Build our Nodes

# shout function - node
def shout(state: State) -> dict:
  _text = str(state['text']).upper()
  _steps = state['steps'] + 1

  return {"text": _text, "steps": _steps}


# excite function - node
def excite(state: State) -> dict:
   _text = str(state['text']) + " !!!"
   _steps = state['steps'] + 1

   return {"text": _text, "steps": _steps}

# Wire the nodes
from langgraph.graph import StateGraph, START, END

# Build the Graph
builder = StateGraph(State)


# Add the nodes to the Graph
builder.add_node("shout", shout)
builder.add_node("excite", excite)


# Add the Edges
builder.add_edge(START, "shout")
builder.add_edge("shout", "excite")
builder.add_edge("excite", END)


# Compile the Graph
graph = builder.compile()

# Run the workflow with invoke and stream the resulting state
if __name__ == "__main__":
  initial_state = {"text": "My Name is Nikhil", "steps": 0}

  print(graph.invoke(initial_state))

  # Stream the full state after each step
  for value in graph.stream(initial_state, stream_mode="values"):
    print(value)

  # Stream only the updates produced by each node
  for update in graph.stream(initial_state, stream_mode="updates"):
    print(update)

"""ReAct tool agent using Ollama function calling."""
import argparse
import ast
import math
import operator
from collections.abc import Mapping

from agent_building.config import chat


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _checked_number(value: int | float) -> int | float:
    if type(value) not in (int, float):
        raise ValueError("Only real-number arithmetic is supported.")
    if isinstance(value, int) and value.bit_length() > 1024:
        raise ValueError("The calculated number is too large.")
    if isinstance(value, float) and (
        not math.isfinite(value) or abs(value) > 1e100
    ):
        raise ValueError("The calculated number is outside the supported range.")
    return value


def _evaluate(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return _checked_number(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent magnitude must be 100 or less.")
        return _checked_number(_BINARY_OPERATORS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        return _checked_number(_UNARY_OPERATORS[type(node.op)](_evaluate(node.operand)))
    raise ValueError("Only basic arithmetic expressions are supported.")


def calculator(expression: str) -> str:
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid arithmetic expression.") from exc
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise ValueError("Arithmetic expression is too complex.")
    return str(_evaluate(tree))


def get_weather(location: str) -> str:
    return f"{location}: 72F, sunny (mock data)"

TOOL_IMPLS = {"calculator": calculator, "get_weather": get_weather}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate a math expression.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {"location": {"type": "string"}},
                "required": ["location"],
            },
        },
    },
]


def react_agent(system_prompt: str, query: str, max_iters: int = 6) -> str:
    if max_iters < 1:
        raise ValueError("max_iters must be at least 1.")

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": query},
    ]

    for _ in range(max_iters):
        msg = chat(messages, tools=TOOLS).message
        messages.append(msg)

        if not msg.tool_calls:
            return msg.content or ""

        for tc in msg.tool_calls:
            name = tc.function.name
            implementation = TOOL_IMPLS.get(name)
            if implementation is None:
                raise ValueError(f"Unknown tool requested: {name}")
            args = tc.function.arguments
            if not isinstance(args, Mapping):
                raise ValueError(f"Arguments for {name} must be a JSON object.")
            result = implementation(**args)
            messages.append({
                "role":          "tool",
                "tool_call_id":  tc.id,
                "content":       str(result),
            })

    return "Maximum tool-call rounds reached before a final answer."


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the ReAct tool-use example.")
    parser.add_argument(
        "query",
        nargs="*",
        help="Question for the agent (defaults to the Tokyo weather example).",
    )
    args = parser.parse_args()
    query = " ".join(args.query) or (
        "What's the weather in Tokyo, and what's that in Celsius?"
    )
    print(react_agent("You are a research assistant. Use tools as needed.", query))


if __name__ == "__main__":
    main()
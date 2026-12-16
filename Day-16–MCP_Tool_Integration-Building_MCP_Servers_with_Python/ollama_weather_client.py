import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

import ollama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def create_ollama_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        }
        for tool in mcp_tools
    ]


async def run(model: str, prompt: str) -> None:
    server_path = Path(__file__).with_name("weather.py")
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)],
        cwd=server_path.parent,
    )

    async with ollama.AsyncClient() as ollama_client:
        async with stdio_client(server) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                mcp_tools = (await session.list_tools()).tools
                ollama_tools = create_ollama_tools(mcp_tools)
                messages: list[dict[str, Any]] = [
                    {"role": "user", "content": prompt}
                ]

                for _ in range(5):
                    response = await ollama_client.chat(
                        model=model,
                        messages=messages,
                        tools=ollama_tools,
                        think=False,
                    )
                    messages.append(response.message.model_dump(exclude_none=True))

                    if not response.message.tool_calls:
                        print(response.message.content)
                        return

                    for tool_call in response.message.tool_calls:
                        name = tool_call.function.name
                        result = await session.call_tool(
                            name,
                            arguments=tool_call.function.arguments,
                        )
                        text = "\n".join(
                            item.text
                            for item in result.content
                            if hasattr(item, "text")
                        )
                        if not text:
                            raise RuntimeError(f"MCP tool {name!r} returned no text.")
                        messages.append(
                            {
                                "role": "tool",
                                "tool_name": name,
                                "content": text,
                            }
                        )

                raise RuntimeError("Ollama exceeded the five-round tool-call limit.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Use a local Ollama model to call the weather MCP server."
    )
    parser.add_argument("--model", default="gemma4:latest")
    parser.add_argument(
        "prompt",
        nargs="+",
        help='For example: "Get the weather forecast for latitude 37.77, longitude -122.42"',
    )
    args = parser.parse_args()
    asyncio.run(run(args.model, " ".join(args.prompt)))


if __name__ == "__main__":
    main()

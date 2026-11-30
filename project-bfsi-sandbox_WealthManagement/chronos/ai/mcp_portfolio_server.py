"""Serve one demo investor's portfolio reads over MCP stdio."""

import argparse

import anyio
from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from chronos.ai.portfolio_reads import PORTFOLIO_READS, PortfolioReads
from chronos.business_investor_accounts import get_account_for_investor_user
from chronos.storage_sqlite_tables_and_sessions import SessionLocal


def create_portfolio_mcp_server(investor_user_id: int) -> Server[None]:
    """Bind the investor at launch and publish a fixed read-only tool catalog."""
    with SessionLocal() as db:
        get_account_for_investor_user(db, investor_user_id)

    async def list_tools(_context, _params) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[
            types.Tool(
                name=name,
                description=operation.__doc__,
                input_schema={"type": "object", "properties": {}, "additionalProperties": False},
                annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=False),
            )
            for name, operation in PORTFOLIO_READS.items()
        ])

    def read_portfolio_tool(name: str) -> str:
        with SessionLocal() as db:
            account = get_account_for_investor_user(db, investor_user_id)
            return PORTFOLIO_READS[name](PortfolioReads(db, account))

    async def call_tool(_context, params: types.CallToolRequestParams) -> types.CallToolResult:
        if params.name not in PORTFOLIO_READS or params.arguments:
            return types.CallToolResult(
                is_error=True,
                content=[types.TextContent(type="text", text="Use a listed portfolio tool without arguments.")],
            )
        result = await anyio.to_thread.run_sync(read_portfolio_tool, params.name)
        return types.CallToolResult(content=[types.TextContent(type="text", text=result)])

    return Server("Chronos Portfolio", on_list_tools=list_tools, on_call_tool=call_tool)


async def serve_portfolio_over_stdio(investor_user_id: int) -> None:
    server = create_portfolio_mcp_server(investor_user_id)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--investor-user-id", type=int, required=True)
    args = parser.parse_args()
    anyio.run(serve_portfolio_over_stdio, args.investor_user_id)


if __name__ == "__main__":
    main()

"""Connect the synchronous portfolio agent to its local MCP server."""

import sys
from collections.abc import Iterator
from contextlib import contextmanager

from anyio.from_thread import BlockingPortal, start_blocking_portal
from llama_index.core.tools import FunctionTool
from mcp import Client, StdioServerParameters, types
from mcp.shared.exceptions import MCPError

from chronos.ai.portfolio_reads import PORTFOLIO_READS
from chronos.storage_sqlite_tables_and_sessions import PROJECT_ROOT


def _stdio_server_parameters(investor_user_id: int, database_url: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "chronos.ai.mcp_portfolio_server", "--investor-user-id", str(investor_user_id)],
        cwd=PROJECT_ROOT,
        env={"CHRONOS_DATABASE_URL": database_url},
    )


def _bind_mcp_tool(portal: BlockingPortal, client: Client, tool: types.Tool) -> FunctionTool:
    def read_from_mcp() -> str:
        result = portal.call(client.call_tool, tool.name, {})
        if (
            result.is_error
            or len(result.content) != 1
            or not isinstance(result.content[0], types.TextContent)
        ):
            raise RuntimeError(f"The portfolio MCP tool did not return a result: {tool.name}")
        return result.content[0].text

    return FunctionTool.from_defaults(fn=read_from_mcp, name=tool.name, description=tool.description)


@contextmanager
def connect_portfolio_mcp_tools(investor_user_id: int, database_url: str) -> Iterator[list[FunctionTool]]:
    client = Client(_stdio_server_parameters(investor_user_id, database_url), read_timeout_seconds=10)
    try:
        with start_blocking_portal() as portal, portal.wrap_async_context_manager(client):
            discovered = {tool.name: tool for tool in portal.call(client.list_tools).tools}
            if discovered.keys() != PORTFOLIO_READS.keys():
                raise RuntimeError("The portfolio MCP server returned an unexpected tool catalog")
            yield [_bind_mcp_tool(portal, client, discovered[name]) for name in PORTFOLIO_READS]
    except (MCPError, OSError, TimeoutError, ExceptionGroup) as error:
        raise RuntimeError("Could not complete the portfolio MCP connection") from error

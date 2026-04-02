# client.py
"""
MCP Client — connects to the MCP server and provides simple sync wrappers.

Usage in agents:
    from mcp_server.client import MCPClient

    mcp = MCPClient()
    contacts = mcp.call("get_contacts", {"department": "HR"})
    task_id  = mcp.call("create_review_task", {"payload": {...}})
"""
import json
import asyncio
import logging
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

logger = logging.getLogger(__name__)


class MCPClient:
    """Sync wrapper around the MCP client for easy use in LangGraph agents."""

    def __init__(self):
        self._session = None
        self._read = None
        self._write = None
        self._cm = None  # context manager for stdio_client
        self._connected = False

    async def _connect(self):
        """Connect to the MCP server via stdio."""
        if self._connected:
            return

        server_params = StdioServerParameters(
            command="python",
            args=["-m", "mcp_server.server"],
        )
        self._cm = stdio_client(server_params)
        self._read, self._write = await self._cm.__aenter__()
        self._session = ClientSession(self._read, self._write)
        await self._session.__aenter__()
        await self._session.initialize()
        self._connected = True
        logger.info("MCP client connected to server")

    async def _call_async(self, tool_name: str, arguments: dict = None) -> any:
        """Call an MCP tool asynchronously."""
        await self._connect()
        result = await self._session.call_tool(tool_name, arguments or {})
        # Parse the JSON response from the text content
        if result.content and len(result.content) > 0:
            return json.loads(result.content[0].text)
        return None

    def call(self, tool_name: str, arguments: dict = None) -> any:
        """
        Call an MCP tool synchronously (convenience wrapper).
        Works from both sync and async contexts.
        """
        try:
            loop = asyncio.get_running_loop()
            # We're inside an async context — use a new thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self._call_async(tool_name, arguments))
                return future.result()
        except RuntimeError:
            # No running loop — safe to use asyncio.run
            return asyncio.run(self._call_async(tool_name, arguments))

    async def close(self):
        """Close the MCP connection."""
        if self._session:
            await self._session.__aexit__(None, None, None)
        if self._cm:
            await self._cm.__aexit__(None, None, None)
        self._connected = False

    async def list_tools(self) -> list:
        """List all available tools on the server."""
        await self._connect()
        result = await self._session.list_tools()
        return result.tools

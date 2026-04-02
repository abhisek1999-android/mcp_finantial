# run.py
"""
Entry point — starts the Reviewer API server.

Usage:
    python -m mcp_server.run           # starts reviewer API on port 8001
    python -m mcp_server.server        # starts MCP server (stdio, used by agents)
"""
import uvicorn


def main():
    print("Starting Reviewer API on http://localhost:8001")
    uvicorn.run("mcp_server.reviewer_api:app", host="0.0.0.0", port=8001, reload=True)


if __name__ == "__main__":
    main()

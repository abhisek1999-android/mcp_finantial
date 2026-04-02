# server.py
"""
MCP Server — exposes database tools over the Model Context Protocol.

Tools available:
  1. get_contacts        — fetch department contacts from PostgreSQL
  2. add_contact         — add a new department contact
  3. create_review_task  — create a human review task
  4. get_review_task     — check status of a review task
  5. set_review_decision — approve/reject/edit a review task
  6. list_pending_tasks  — list all pending review tasks
  7. check_sensitive     — check text for sensitive patterns
  8. get_sensitive_patterns — get known sensitive data patterns

Start:  python -m mcp_server.server
start: npx @modelcontextprotocol/inspector python server.py
"""
import json
import logging
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from db_tools import (
    get_contacts,
    add_contact,
    create_review_task,
    get_review_task,
    set_review_decision,
    list_pending_tasks,
    check_sensitive_text,
    get_sensitive_patterns,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create MCP server instance
mcp = Server("policy-compliance-db")


# ─────────────────────────────────────────────
# Register tools
# ─────────────────────────────────────────────
@mcp.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_contacts",
            description="Get department contacts. Optionally filter by department name (HR, IT, Finance, Admin).",
            inputSchema={
                "type": "object",
                "properties": {
                    "department": {"type": "string", "description": "Department name to filter by (optional)"}
                },
            },
        ),
        Tool(
            name="add_contact",
            description="Add a new department contact to the database.",
            inputSchema={
                "type": "object",
                "properties": {
                    "department": {"type": "string"},
                    "contact_person": {"type": "string"},
                    "email": {"type": "string"},
                    "designation": {"type": "string"},
                    "phone": {"type": "string"},
                    "extension": {"type": "string"},
                    "location": {"type": "string"},
                },
                "required": ["department", "contact_person", "email"],
            },
        ),
        Tool(
            name="create_review_task",
            description="Create a new pending human review task. Returns the task_id.",
            inputSchema={
                "type": "object",
                "properties": {
                    "payload": {"type": "object", "description": "Task payload (tool, arguments, evidence, context)"}
                },
                "required": ["payload"],
            },
        ),
        Tool(
            name="get_review_task",
            description="Get the status and details of a review task by its ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"}
                },
                "required": ["task_id"],
            },
        ),
        Tool(
            name="set_review_decision",
            description="Set the human reviewer's decision on a task (approve, edit, or reject).",
            inputSchema={
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"},
                    "decision": {"type": "string", "enum": ["approve", "edit", "reject"]},
                    "new_args": {"type": "object", "description": "Updated arguments if decision is 'edit'"},
                    "comments": {"type": "string"},
                },
                "required": ["task_id", "decision"],
            },
        ),
        Tool(
            name="list_pending_tasks",
            description="List all review tasks that are still pending human approval.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="check_sensitive",
            description="Check if text contains known sensitive patterns (secrets, keys, tokens, PII).",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to check for sensitive content"}
                },
                "required": ["text"],
            },
        ),
        Tool(
            name="get_sensitive_patterns",
            description="Get known sensitive data patterns from the database, optionally filtered by type.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pattern_type": {"type": "string", "description": "Filter by type: jwt, secret, private_key, certificate, etc."}
                },
            },
        ),
    ]


@mcp.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Route tool calls to the correct db_tools function."""
    logger.info("MCP tool called: %s(%s)", name, arguments)

    try:
        if name == "get_contacts":
            result = get_contacts(department=arguments.get("department"))

        elif name == "add_contact":
            result = add_contact(**arguments)

        elif name == "create_review_task":
            task_id = create_review_task(payload=arguments["payload"])
            result = {"task_id": task_id}

        elif name == "get_review_task":
            result = get_review_task(task_id=arguments["task_id"])

        elif name == "set_review_decision":
            ok = set_review_decision(
                task_id=arguments["task_id"],
                decision=arguments["decision"],
                new_args=arguments.get("new_args"),
                comments=arguments.get("comments"),
            )
            result = {"success": ok}

        elif name == "list_pending_tasks":
            result = list_pending_tasks()

        elif name == "check_sensitive":
            result = check_sensitive_text(text=arguments["text"])

        elif name == "get_sensitive_patterns":
            result = get_sensitive_patterns(pattern_type=arguments.get("pattern_type"))

        else:
            result = {"error": f"Unknown tool: {name}"}

        return [TextContent(type="text", text=json.dumps(result, default=str))]

    except Exception as e:
        logger.error("MCP tool error: %s — %s", name, e)
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────
async def main():
    logger.info("Starting MCP server: policy-compliance-db")
    async with stdio_server() as (read_stream, write_stream):
        await mcp.run(read_stream, write_stream, mcp.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

# reviewer_api.py
"""
FastAPI reviewer dashboard — now uses db_tools directly for database operations.
Moved from api/reviewer_api.py into the mcp_server package.

Run:  uvicorn mcp_server.reviewer_api:app --port 8001
"""
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from jinja2 import Template
from pathlib import Path
import uvicorn

from mcp_server.db_tools import (
    get_review_task,
    set_review_decision,
    list_pending_tasks,
)

app = FastAPI(title="Policy Compliance Reviewer")

TEMPLATE = (Path(__file__).parent.parent / "reviewer_ui.html").read_text()


@app.get("/", response_class=HTMLResponse)
def dashboard():
    """Show all pending review tasks."""
    pending = list_pending_tasks()
    html = Template(TEMPLATE).render(tasks=pending)
    return HTMLResponse(html)


@app.get("/task/{task_id}", response_class=HTMLResponse)
def view_task(task_id: str):
    """View a single review task."""
    task = get_review_task(task_id)
    if not task:
        return HTMLResponse("Not found", status_code=404)
    html = Template(TEMPLATE).render(task=task, task_id=task_id)
    return HTMLResponse(html)


@app.post("/task/{task_id}/decision")
def submit_decision(
    task_id: str,
    decision: str = Form(...),
    comments: str = Form(None),
    recipient: str = Form(None),
    subject: str = Form(None),
    body: str = Form(None),
):
    """Submit a reviewer decision (approve/edit/reject)."""
    task = get_review_task(task_id)
    if not task:
        return {"ok": False}
    new_args = None
    if decision == "edit":
        new_args = {"recipient": recipient, "subject": subject, "body": body}
    set_review_decision(task_id, decision, new_args=new_args, comments=comments)
    return RedirectResponse("/", status_code=302)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)

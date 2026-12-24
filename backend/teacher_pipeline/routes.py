from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from pathlib import Path

from backend.app.repositories.json_repository import JsonRepository

from backend.teacher_pipeline.models import TeacherSubmission
from backend.teacher_pipeline.repository import TeacherSubmissionRepository

router = APIRouter(prefix="/api/teacher", tags=["teacher"])
repository = TeacherSubmissionRepository()
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
assignments = JsonRepository(DATA_DIR / "assignments.json")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("/papers")
def list_papers(teacher_id: str = "") -> list:
    rows = assignments.list()
    if teacher_id:
        rows = [row for row in rows if row.get("teacher_id") == teacher_id]
    return rows


@router.get("/dashboard")
def teacher_dashboard(teacher_id: str = "") -> dict:
    rows = list_papers(teacher_id)
    counts = {"Pending": 0, "In Progress": 0, "Evaluated": 0, "Submitted": 0}
    for row in rows:
        status = row.get("status", "Pending")
        if status in counts:
            counts[status] += 1
    return {"allocated": len(rows), "pending": counts["Pending"], "in_progress": counts["In Progress"], "completed": counts["Evaluated"] + counts["Submitted"], "papers": rows}


@router.post("/papers/{paper_id}/start")
def start_paper(paper_id: str) -> dict:
    row = assignments.get(paper_id)
    if not row:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if row.get("status") in {"Submitted", "Evaluated"}:
        raise HTTPException(status_code=409, detail="Submitted assignments cannot be modified.")
    updated = assignments.update(paper_id, {"status": "In Progress", "started_at": row.get("started_at") or now()})
    return updated or row


@router.post("/papers/{paper_id}/submit")
def submit_paper(paper_id: str, submission: TeacherSubmission) -> dict:
    if submission.paper_id != paper_id:
        raise HTTPException(status_code=400, detail="Paper ID mismatch.")
    row = assignments.get(paper_id)
    if not row:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if row.get("status") in {"Submitted", "Evaluated"}:
        raise HTTPException(status_code=409, detail="Submitted assignments cannot be modified.")
    saved = repository.save(submission)
    assignments.update(paper_id, {
        "status": "Submitted",
        "submitted_at": submission.submitted_at or now(),
        "evaluation": saved.model_dump(),
        "result_published": False,
    })
    return {"status": "submitted", "paper": saved.model_dump()}


@router.get("/papers/{paper_id}")
def get_paper(paper_id: str) -> dict:
    submission = repository.get(paper_id)
    if submission is None:
        raise HTTPException(status_code=404, detail="No submitted result found.")
    return submission.model_dump()

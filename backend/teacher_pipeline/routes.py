from fastapi import APIRouter, HTTPException

from backend.teacher_pipeline.models import TeacherSubmission
from backend.teacher_pipeline.repository import TeacherSubmissionRepository

router = APIRouter(prefix="/api/teacher", tags=["teacher"])
repository = TeacherSubmissionRepository()


@router.post("/papers/{paper_id}/submit")
def submit_paper(paper_id: str, submission: TeacherSubmission) -> dict:
    if submission.paper_id != paper_id:
        raise HTTPException(status_code=400, detail="Paper ID mismatch.")
    saved = repository.save(submission)
    return {"status": "submitted", "paper": saved.model_dump()}


@router.get("/papers/{paper_id}")
def get_paper(paper_id: str) -> dict:
    submission = repository.get(paper_id)
    if submission is None:
        raise HTTPException(status_code=404, detail="No submitted result found.")
    return submission.model_dump()

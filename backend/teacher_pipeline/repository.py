from typing import Dict, Optional

from backend.teacher_pipeline.models import TeacherSubmission


class TeacherSubmissionRepository:
    """Temporary in-memory repository. Database integration can replace this class."""

    def __init__(self) -> None:
        self._submissions: Dict[str, TeacherSubmission] = {}

    def save(self, submission: TeacherSubmission) -> TeacherSubmission:
        self._submissions[submission.paper_id] = submission
        return submission

    def get(self, paper_id: str) -> Optional[TeacherSubmission]:
        return self._submissions.get(paper_id)

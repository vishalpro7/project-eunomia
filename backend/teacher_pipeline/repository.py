import json
import os
from pathlib import Path
from threading import RLock
from typing import Dict, Optional

from backend.teacher_pipeline.models import TeacherSubmission


class TeacherSubmissionRepository:
    """JSON-backed repository for teacher submissions."""

    def __init__(self) -> None:
        data_dir = Path(__file__).resolve().parent.parent / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = data_dir / "evaluations.json"
        self.lock = RLock()
        if not self.file_path.exists():
            self.file_path.write_text("[]", encoding="utf-8")

    def _read(self) -> Dict[str, Dict]:
        try:
            rows = json.loads(self.file_path.read_text(encoding="utf-8"))
            if isinstance(rows, list):
                return {row["paper_id"]: row for row in rows if isinstance(row, dict) and row.get("paper_id")}
        except (json.JSONDecodeError, OSError):
            pass
        return {}

    def _write(self, submissions: Dict[str, Dict]) -> None:
        tmp = self.file_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(list(submissions.values()), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.file_path)

    def save(self, submission: TeacherSubmission) -> TeacherSubmission:
        with self.lock:
            submissions = self._read()
            submissions[submission.paper_id] = submission.model_dump()
            self._write(submissions)
        return submission

    def get(self, paper_id: str) -> Optional[TeacherSubmission]:
        row = self._read().get(paper_id)
        return TeacherSubmission.model_validate(row) if row else None

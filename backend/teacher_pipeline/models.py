from typing import List, Optional

from pydantic import BaseModel


class TeacherQuestionResult(BaseModel):
    question_id: str
    ai_marks: float
    ai_max_marks: float
    teacher_marks: float
    reason: str = ""
    ai_explanation: str = ""


class TeacherSubmission(BaseModel):
    paper_id: str
    original_answer_sheet: str
    answer_key: str
    questions: List[TeacherQuestionResult]
    final_total_marks: float
    submitted_at: Optional[str] = None

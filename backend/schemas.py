from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class RubricItemInput(BaseModel):
    item_id: str = Field(..., min_length=1)
    concept: str = Field(..., min_length=1)
    marks: float = Field(..., ge=0.0)
    hint_keywords: List[str] = Field(default_factory=list)


class PageBoxInput(BaseModel):
    page_number: int = Field(..., ge=1)
    box_norm: List[float] = Field(..., min_length=4, max_length=4)


class CropExtractRequest(BaseModel):
    pdf_name: str
    page_number: int = Field(default=1, ge=1)
    question_id: str = Field(default="18")
    box_norm: List[float] = Field(default_factory=lambda: [0.0, 0.0, 1.0, 1.0])
    boxes: Optional[List[PageBoxInput]] = None


class CropExtractResponse(BaseModel):
    question_id: str
    detected_question_id: Optional[str] = None
    page_number: int
    crop_image_url: str
    extracted_text: str
    line_count: int
    confidence: float


class AnswerKeyUploadResponse(BaseModel):
    key_name: str
    questions_found: List[str]
    rubrics_by_question: Dict[str, List[RubricItemInput]]


class EvaluateRequest(BaseModel):
    pdf_name: str
    page_number: int = Field(default=1, ge=1)
    question_id: str = Field(default="18")
    box_norm: List[float] = Field(default_factory=lambda: [0.0, 0.0, 1.0, 1.0])
    boxes: Optional[List[PageBoxInput]] = None
    student_text: str = Field(default="")
    rubric: List[RubricItemInput]


class RubricItemScore(BaseModel):
    item_id: str
    concept: str
    best_similarity: float
    matched_hints: List[str]
    awarded_marks: float
    max_marks: float
    status: str
    matched_snippet: str


class EvaluateResponse(BaseModel):
    question_id: str
    page_number: int
    crop_image_url: str
    total_marks: float
    max_marks: float
    items: List[RubricItemScore]
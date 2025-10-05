from pydantic import BaseModel, validator
from datetime import datetime
from typing import List, Optional, Dict, Any


class ResumeCreate(BaseModel):
    title: str
    content: str
    candidate_name: Optional[str] = None

    @validator('content')
    def content_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Resume content cannot be empty')
        return v.strip()

    @validator('title')
    def title_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Resume title cannot be empty')
        return v.strip()


class ResumeResponse(BaseModel):
    id: int
    title: str
    content: str
    candidate_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class RankingRequest(BaseModel):
    keywords: List[str]
    resume_id: Optional[int] = None
    text_content: Optional[str] = None

    @validator('keywords')
    def keywords_must_not_be_empty(cls, v):
        if not v:
            raise ValueError('Keywords list cannot be empty')
        return [kw.strip().lower() for kw in v if kw.strip()]

    @validator('text_content')
    def validate_content_or_resume_id(cls, v, values):
        if not values.get('resume_id') and not v:
            raise ValueError('Either resume_id or text_content must be provided')
        return v


class RankingResponse(BaseModel):
    id: Optional[int]
    resume_id: Optional[int]
    score: int
    max_score: int
    percentage: float
    matches: Dict[str, bool]
    details: Optional[Dict[str, Any]] = None
    keywords: List[str]
    resume_title: Optional[str] = None
    candidate_name: Optional[str] = None


class KeywordSetCreate(BaseModel):
    keywords: List[str]
    category: str
    weight: Optional[float] = 1.0

    @validator('keywords')
    def keywords_must_not_be_empty(cls, v):
        if not v:
            raise ValueError('Keywords list cannot be empty')
        return [kw.strip().lower() for kw in v if kw.strip()]

    @validator('category')
    def category_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Category cannot be empty')
        return v.strip().lower()

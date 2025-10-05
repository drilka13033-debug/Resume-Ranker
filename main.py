import re
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc
import logging

from database import get_db, engine
from models import Base, Resume, RankingResult, Keyword
from schemas import ResumeCreate, ResumeResponse, RankingRequest, RankingResponse, KeywordSetCreate
from text_processor import TextProcessor

Base.metadata.create_all(bind=engine)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Resume Ranker API",
    description="Resume ranking and filtering service using keyword matching",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

text_processor = TextProcessor()


@app.get("/", tags=["Info"])
async def root():
    return {
        "message": "Resume Ranker API",
        "version": "1.0.0",
        "endpoints": {
            "resumes": "/resumes/",
            "ranking": "/ranking/",
            "keywords": "/keywords/",
            "docs": "/docs"
        }
    }


@app.post("/resumes/", response_model=ResumeResponse, tags=["Resumes"])
async def create_resume(resume: ResumeCreate, db: Session = Depends(get_db)):
    db_resume = Resume(
        title=resume.title,
        content=resume.content,
        candidate_name=resume.candidate_name,
        created_at=datetime.utcnow()
    )
    db.add(db_resume)
    db.commit()
    db.refresh(db_resume)

    logger.info(f"Created resume: {db_resume.title} (ID: {db_resume.id})")
    return db_resume


@app.get("/resumes/", response_model=List[ResumeResponse], tags=["Resumes"])
async def get_resumes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    resumes = db.query(Resume).offset(skip).limit(limit).all()
    return resumes


@app.get("/resumes/{resume_id}", response_model=ResumeResponse, tags=["Resumes"])
async def get_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@app.delete("/resumes/{resume_id}", tags=["Resumes"])
async def delete_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    db.delete(resume)
    db.commit()
    return {"message": "Resume deleted successfully"}


@app.post("/resumes/upload/", response_model=ResumeResponse, tags=["Resumes"])
async def upload_resume_file(
    file: UploadFile = File(...),
    title: str = "Uploaded Resume",
    candidate_name: Optional[str] = None,
    db: Session = Depends(get_db)
):
    if file.content_type not in ["text/plain", "application/pdf"]:
        raise HTTPException(status_code=400, detail="Only text and PDF files are supported")

    content = await file.read()

    if file.content_type == "text/plain":
        text_content = content.decode('utf-8')
    else:
        text_content = text_processor.extract_text_from_pdf(content)

    db_resume = Resume(
        title=title,
        content=text_content,
        candidate_name=candidate_name or "Unknown",
        created_at=datetime.utcnow()
    )
    db.add(db_resume)
    db.commit()
    db.refresh(db_resume)

    logger.info(f"Uploaded resume file: {file.filename} (ID: {db_resume.id})")
    return db_resume


@app.post("/ranking/single/", response_model=RankingResponse, tags=["Ranking"])
async def rank_single_resume(request: RankingRequest, db: Session = Depends(get_db)):
    if request.resume_id:
        resume = db.query(Resume).filter(Resume.id == request.resume_id).first()
        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found")
        text_content = resume.content
    else:
        text_content = request.text_content

    if not text_content:
        raise HTTPException(status_code=400, detail="No content to analyze")

    score, matches, details = text_processor.rank_text(text_content, request.keywords)

    result = RankingResult(
        resume_id=request.resume_id,
        keywords=request.keywords,
        score=score,
        matches=matches,
        details=details,
        created_at=datetime.utcnow()
    )
    db.add(result)
    db.commit()
    db.refresh(result)

    return {
        "id": result.id,
        "resume_id": request.resume_id,
        "score": score,
        "max_score": len(request.keywords),
        "percentage": round((score / len(request.keywords)) * 100, 2),
        "matches": matches,
        "details": details,
        "keywords": request.keywords
    }


@app.post("/ranking/batch/", response_model=List[RankingResponse], tags=["Ranking"])
async def rank_multiple_resumes(
    keywords: List[str],
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    resumes = db.query(Resume).offset(skip).limit(limit).all()

    if not resumes:
        raise HTTPException(status_code=404, detail="No resumes found")

    results = []
    for resume in resumes:
        score, matches, details = text_processor.rank_text(resume.content, keywords)

        result = RankingResult(
            resume_id=resume.id,
            keywords=keywords,
            score=score,
            matches=matches,
            details=details,
            created_at=datetime.utcnow()
        )
        db.add(result)

        results.append({
            "id": None,
            "resume_id": resume.id,
            "score": score,
            "max_score": len(keywords),
            "percentage": round((score / len(keywords)) * 100, 2),
            "matches": matches,
            "details": details,
            "keywords": keywords,
            "resume_title": resume.title,
            "candidate_name": resume.candidate_name
        })

    db.commit()

    results.sort(key=lambda x: x["score"], reverse=True)
    return results


@app.post("/keywords/", tags=["Keywords"])
async def create_keyword_set(keyword_set: KeywordSetCreate, db: Session = Depends(get_db)):
    for keyword in keyword_set.keywords:
        db_keyword = Keyword(
            name=keyword.lower(),
            category=keyword_set.category,
            weight=keyword_set.weight or 1.0
        )
        db.add(db_keyword)

    db.commit()
    return {"message": f"Added {len(keyword_set.keywords)} keywords to category {keyword_set.category}"}


@app.get("/keywords/", tags=["Keywords"])
async def get_keywords(category: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Keyword)
    if category:
        query = query.filter(Keyword.category == category)

    keywords = query.all()

    result = {}
    for keyword in keywords:
        if keyword.category not in result:
            result[keyword.category] = []
        result[keyword.category].append({
            "name": keyword.name,
            "weight": keyword.weight
        })

    return result


@app.get("/ranking/history/", tags=["Ranking"])
async def get_ranking_history(
    resume_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    query = db.query(RankingResult)
    if resume_id:
        query = query.filter(RankingResult.resume_id == resume_id)

    results = query.order_by(desc(RankingResult.created_at)).offset(skip).limit(limit).all()

    return [{
        "id": result.id,
        "resume_id": result.resume_id,
        "score": result.score,
        "matches": result.matches,
        "keywords": result.keywords,
        "created_at": result.created_at.isoformat()
    } for result in results]


@app.get("/analytics/", tags=["Analytics"])
async def get_analytics(db: Session = Depends(get_db)):
    total_resumes = db.query(Resume).count()
    total_rankings = db.query(RankingResult).count()

    avg_scores = db.query(RankingResult).all()
    if avg_scores:
        average_score = sum(r.score for r in avg_scores) / len(avg_scores)
    else:
        average_score = 0

    return {
        "total_resumes": total_resumes,
        "total_rankings": total_rankings,
        "average_score": round(average_score, 2)
    }


@app.get("/health", tags=["Health"])
async def health_check(db: Session = Depends(get_db)):
    try:
        db.execute("SELECT 1")
        db_status = "OK"
    except Exception as e:
        db_status = f"ERROR: {e}"

    return {
        "status": "OK" if db_status == "OK" else "ERROR",
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

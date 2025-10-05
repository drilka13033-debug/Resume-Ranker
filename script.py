# Создаю профессиональный проект резюме-ранжировщика

# main.py
main_py = '''import re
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
'''

# models.py
models_py = '''from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Resume(Base):
    __tablename__ = "resumes"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    candidate_name = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class RankingResult(Base):
    __tablename__ = "ranking_results"
    
    id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, nullable=True)
    keywords = Column(JSON, nullable=False)
    score = Column(Integer, nullable=False)
    matches = Column(JSON, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class Keyword(Base):
    __tablename__ = "keywords"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    category = Column(String(50), nullable=False)
    weight = Column(Float, default=1.0)
'''

# database.py
database_py = '''import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://ranker_user:ranker_password@localhost:5432/resume_ranker_db"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''

# schemas.py
schemas_py = '''from pydantic import BaseModel, validator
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
'''

# text_processor.py
text_processor_py = '''import re
from typing import List, Dict, Tuple, Any
import logging

logger = logging.getLogger(__name__)


class TextProcessor:
    def __init__(self):
        self.stop_words = {
            'и', 'в', 'на', 'с', 'по', 'для', 'или', 'а', 'но', 'как', 'что', 'это',
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with'
        }
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove special characters, keep alphanumeric and spaces
        text = re.sub(r'[^a-zA-Zа-яА-Я0-9\s+#.-]', ' ', text)
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text.strip())
        return text.lower()
    
    def extract_keywords_from_text(self, text: str, min_length: int = 3) -> List[str]:
        """Extract potential keywords from text"""
        clean_text = self.clean_text(text)
        words = clean_text.split()
        
        keywords = []
        for word in words:
            if (len(word) >= min_length and 
                word not in self.stop_words and 
                not word.isdigit()):
                keywords.append(word)
        
        return list(set(keywords))
    
    def rank_text(self, text: str, keywords: List[str]) -> Tuple[int, Dict[str, bool], Dict[str, Any]]:
        """Rank text based on keyword matches"""
        clean_text = self.clean_text(text)
        matches = {}
        keyword_positions = {}
        
        score = 0
        for keyword in keywords:
            keyword_lower = keyword.lower().strip()
            
            # Simple substring match
            if keyword_lower in clean_text:
                matches[keyword] = True
                score += 1
                
                # Find all positions of the keyword
                positions = []
                start = 0
                while True:
                    pos = clean_text.find(keyword_lower, start)
                    if pos == -1:
                        break
                    positions.append(pos)
                    start = pos + 1
                
                keyword_positions[keyword] = positions
            else:
                matches[keyword] = False
        
        details = {
            'total_words': len(clean_text.split()),
            'keyword_positions': keyword_positions,
            'match_density': round(score / len(clean_text.split()) * 100, 2) if clean_text else 0
        }
        
        return score, matches, details
    
    def extract_text_from_pdf(self, pdf_content: bytes) -> str:
        """Extract text from PDF bytes (simplified implementation)"""
        try:
            # For a real implementation, you'd use PyPDF2 or pdfplumber
            # This is a placeholder that treats PDF as text
            return pdf_content.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            return "PDF content extraction not available"
    
    def compare_resumes(self, resume1: str, resume2: str, keywords: List[str]) -> Dict[str, Any]:
        """Compare two resumes against the same keywords"""
        score1, matches1, details1 = self.rank_text(resume1, keywords)
        score2, matches2, details2 = self.rank_text(resume2, keywords)
        
        return {
            'resume1': {
                'score': score1,
                'matches': matches1,
                'details': details1
            },
            'resume2': {
                'score': score2,
                'matches': matches2,
                'details': details2
            },
            'winner': 'resume1' if score1 > score2 else 'resume2' if score2 > score1 else 'tie'
        }
'''

# requirements.txt
requirements_txt = '''fastapi==0.104.1
uvicorn[standard]==0.24.0
sqlalchemy==2.0.23
psycopg2-binary==2.9.9
pydantic==2.5.0
python-multipart==0.0.6
pytest==7.4.3
pytest-asyncio==0.21.1
httpx==0.25.2
'''

# docker-compose.yml
docker_compose_yml = '''version: '3.8'

services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: resume_ranker_db
      POSTGRES_USER: ranker_user
      POSTGRES_PASSWORD: ranker_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ranker_user -d resume_ranker_db"]
      interval: 30s
      timeout: 10s
      retries: 5

  resume-ranker:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://ranker_user:ranker_password@postgres:5432/resume_ranker_db
    depends_on:
      postgres:
        condition: service_healthy
    volumes:
      - .:/app
    command: uvicorn main:app --host 0.0.0.0 --port 8000 --reload

volumes:
  postgres_data:
'''

# Dockerfile
dockerfile = '''FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \\
    gcc \\
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN adduser --disabled-password --gecos '' appuser && chown -R appuser /app
USER appuser

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
'''

# test_api.py
test_api_py = '''import pytest
from httpx import AsyncClient
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from database import get_db
from models import Base

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


class TestResumes:
    def test_create_resume(self):
        response = client.post(
            "/resumes/",
            json={
                "title": "Python Developer",
                "content": "Python developer with experience in FastAPI and PostgreSQL",
                "candidate_name": "John Doe"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Python Developer"
        assert data["candidate_name"] == "John Doe"
        assert "id" in data
    
    def test_get_resumes(self):
        client.post("/resumes/", json={
            "title": "Test Resume",
            "content": "Test content",
            "candidate_name": "Test User"
        })
        
        response = client.get("/resumes/")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
    
    def test_get_resume_by_id(self):
        create_response = client.post("/resumes/", json={
            "title": "Specific Resume",
            "content": "Specific content",
            "candidate_name": "Specific User"
        })
        resume_id = create_response.json()["id"]
        
        response = client.get(f"/resumes/{resume_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == resume_id
        assert data["title"] == "Specific Resume"


class TestRanking:
    def setup_method(self):
        self.resume_response = client.post("/resumes/", json={
            "title": "Python Developer Resume",
            "content": "Experienced Python developer with skills in FastAPI, PostgreSQL, Docker, and Redis",
            "candidate_name": "Alice Developer"
        })
        self.resume_id = self.resume_response.json()["id"]
    
    def test_rank_single_resume_by_id(self):
        response = client.post(
            "/ranking/single/",
            json={
                "keywords": ["python", "fastapi", "postgresql"],
                "resume_id": self.resume_id
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["score"] == 3
        assert data["max_score"] == 3
        assert data["percentage"] == 100.0
        assert data["matches"]["python"] == True
        assert data["matches"]["fastapi"] == True
        assert data["matches"]["postgresql"] == True
    
    def test_rank_single_resume_by_text(self):
        response = client.post(
            "/ranking/single/",
            json={
                "keywords": ["java", "spring", "mysql"],
                "text_content": "Java developer with Spring framework and MySQL database experience"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["score"] == 3
        assert data["matches"]["java"] == True
        assert data["matches"]["spring"] == True
        assert data["matches"]["mysql"] == True
    
    def test_rank_batch_resumes(self):
        response = client.post(
            "/ranking/batch/",
            json=["python", "docker"]
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        
        first_result = data[0]
        assert "score" in first_result
        assert "matches" in first_result
        assert "percentage" in first_result


class TestKeywords:
    def test_create_keyword_set(self):
        response = client.post(
            "/keywords/",
            json={
                "keywords": ["python", "django", "flask"],
                "category": "backend",
                "weight": 1.5
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "Added 3 keywords" in data["message"]
    
    def test_get_keywords(self):
        client.post("/keywords/", json={
            "keywords": ["react", "vue"],
            "category": "frontend"
        })
        
        response = client.get("/keywords/")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)


class TestAPI:
    def test_root_endpoint(self):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "endpoints" in data
    
    def test_health_check(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "database" in data
    
    def test_analytics(self):
        response = client.get("/analytics/")
        assert response.status_code == 200
        data = response.json()
        assert "total_resumes" in data
        assert "total_rankings" in data


if __name__ == "__main__":
    pytest.main([__file__])
'''

# README.md
readme_md = '''# Resume Ranker

Professional resume ranking and filtering service using keyword matching and scoring algorithms.

## Features

- Resume upload and management (text/PDF)
- Keyword-based ranking and scoring
- Batch processing for multiple resumes
- Keyword management with categories and weights
- Ranking history and analytics
- RESTful API with comprehensive documentation

## Tech Stack

- **FastAPI** - Modern Python web framework
- **PostgreSQL** - Relational database
- **SQLAlchemy** - Database ORM
- **Pydantic** - Data validation
- **Docker** - Containerization
- **Pytest** - Testing framework

## Quick Start

### Using Docker Compose

```bash
git clone <repository-url>
cd resume-ranker
docker-compose up --build
```

Service will be available at: http://localhost:8000

### Development Setup

```bash
# Set environment variables
export DATABASE_URL="postgresql://ranker_user:ranker_password@localhost:5432/resume_ranker_db"

# Install dependencies
pip install -r requirements.txt

# Run application
uvicorn main:app --reload
```

## API Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Resumes
- `POST /resumes/` - Create resume
- `GET /resumes/` - List resumes
- `GET /resumes/{id}` - Get resume by ID
- `DELETE /resumes/{id}` - Delete resume
- `POST /resumes/upload/` - Upload resume file

### Ranking
- `POST /ranking/single/` - Rank single resume
- `POST /ranking/batch/` - Rank multiple resumes
- `GET /ranking/history/` - Get ranking history

### Keywords
- `POST /keywords/` - Create keyword set
- `GET /keywords/` - Get keywords by category

### Analytics
- `GET /analytics/` - Get system analytics
- `GET /health` - Health check

## Usage Examples

### Create Resume

```bash
curl -X POST "http://localhost:8000/resumes/" \\
  -H "Content-Type: application/json" \\
  -d '{
    "title": "Senior Python Developer",
    "content": "Python developer with 5 years experience in FastAPI, PostgreSQL, Docker",
    "candidate_name": "John Smith"
  }'
```

### Rank Resume

```bash
curl -X POST "http://localhost:8000/ranking/single/" \\
  -H "Content-Type: application/json" \\
  -d '{
    "keywords": ["python", "fastapi", "postgresql", "docker"],
    "resume_id": 1
  }'
```

### Batch Ranking

```bash
curl -X POST "http://localhost:8000/ranking/batch/" \\
  -H "Content-Type: application/json" \\
  -d '["python", "sql", "docker"]'
```

### Upload Resume File

```bash
curl -X POST "http://localhost:8000/resumes/upload/" \\
  -F "file=@resume.txt" \\
  -F "title=Uploaded Resume" \\
  -F "candidate_name=Jane Doe"
```

## Ranking Algorithm

The system uses keyword matching with the following features:

- Case-insensitive matching
- Text normalization and cleaning
- Position tracking for matched keywords
- Match density calculation
- Scoring based on keyword presence

## Testing

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test class
pytest test_api.py::TestRanking
```

## Environment Variables

```bash
DATABASE_URL=postgresql://ranker_user:ranker_password@localhost:5432/resume_ranker_db
```

## Project Structure

```
resume-ranker/
├── main.py              # FastAPI application
├── models.py            # SQLAlchemy models
├── schemas.py           # Pydantic schemas
├── database.py          # Database configuration
├── text_processor.py    # Text processing logic
├── requirements.txt     # Python dependencies
├── docker-compose.yml   # Docker services
├── Dockerfile          # Application container
├── test_api.py         # API tests
└── README.md           # Documentation
```

## License

MIT License
'''

# Создаем проект
import os
os.makedirs('resume-ranker', exist_ok=True)

project_files = {
    'main.py': main_py,
    'models.py': models_py,
    'database.py': database_py,
    'schemas.py': schemas_py,
    'text_processor.py': text_processor_py,
    'requirements.txt': requirements_txt,
    'docker-compose.yml': docker_compose_yml,
    'Dockerfile': dockerfile,
    'test_api.py': test_api_py,
    'README.md': readme_md
}

for filename, content in project_files.items():
    filepath = os.path.join('resume-ranker', filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

print("Professional resume ranker project created:")
print("\nresume-ranker/")
for filename in project_files.keys():
    print(f"├── {filename}")

print("\nTo run:")
print("cd resume-ranker")
print("docker-compose up --build")
import pytest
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

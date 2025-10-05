# Исправляю синтаксическое предупреждение в text_processor.py

# text_processor.py (исправленная версия)
text_processor_py_fixed = '''import re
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
        text = re.sub(r'[^a-zA-Zа-яА-Я0-9\\s+#.-]', ' ', text)
        # Normalize whitespace
        text = re.sub(r'\\s+', ' ', text.strip())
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

# Обновляем файл
with open('resume-ranker/text_processor.py', 'w', encoding='utf-8') as f:
    f.write(text_processor_py_fixed)

print("Fixed text_processor.py syntax warning")
print("\nProject structure:")
print("resume-ranker/")
print("├── main.py              # FastAPI application with ranking endpoints")
print("├── models.py            # SQLAlchemy models (Resume, RankingResult, Keyword)")
print("├── database.py          # PostgreSQL connection")
print("├── schemas.py           # Pydantic validation schemas")
print("├── text_processor.py    # Text processing and ranking logic")
print("├── requirements.txt     # Python dependencies")
print("├── docker-compose.yml   # Docker services configuration")
print("├── Dockerfile           # Application container")
print("├── test_api.py          # Comprehensive API tests")
print("└── README.md            # Project documentation")

print("\nTo run:")
print("cd resume-ranker")
print("docker-compose up --build")
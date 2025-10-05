# Resume Ranker

Профессиональный сервис для ранжирования и фильтрации резюме с использованием алгоритмов сопоставления ключевых слов.

## Функциональность

- Загрузка и управление резюме (текстовые файлы/PDF)
- Ранжирование и оценка на основе ключевых слов
- Пакетная обработка нескольких резюме
- Управление ключевыми словами с категориями и весами
- История ранжирования и аналитика
- RESTful API с полной документацией

## Технологический стек

- **FastAPI** - Современный Python веб-фреймворк
- **PostgreSQL** - Реляционная база данных
- **SQLAlchemy** - ORM для работы с БД
- **Pydantic** - Валидация данных
- **Docker** - Контейнеризация
- **Pytest** - Фреймворк для тестирования

## Быстрый старт

### Использование Docker Compose

```bash
git clone <repository-url>
cd resume-ranker
docker-compose up --build
```

Сервис будет доступен по адресу: http://localhost:8000

### Настройка для разработки

```bash
# Установка переменных окружения
export DATABASE_URL="postgresql://ranker_user:ranker_password@localhost:5432/resume_ranker_db"

# Установка зависимостей
pip install -r requirements.txt

# Запуск приложения
uvicorn main:app --reload
```

## Документация API

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Эндпоинты API

### Резюме
- `POST /resumes/` - Создать резюме
- `GET /resumes/` - Получить список резюме
- `GET /resumes/{id}` - Получить резюме по ID
- `DELETE /resumes/{id}` - Удалить резюме
- `POST /resumes/upload/` - Загрузить файл резюме

### Ранжирование
- `POST /ranking/single/` - Ранжировать одно резюме
- `POST /ranking/batch/` - Ранжировать несколько резюме
- `GET /ranking/history/` - Получить историю ранжирования

### Ключевые слова
- `POST /keywords/` - Создать набор ключевых слов
- `GET /keywords/` - Получить ключевые слова по категориям

### Аналитика
- `GET /analytics/` - Получить системную аналитику
- `GET /health` - Проверка работоспособности

## Примеры использования

### Создание резюме

```bash
curl -X POST "http://localhost:8000/resumes/" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Senior Python разработчик",
    "content": "Python разработчик с 5-летним опытом работы с FastAPI, PostgreSQL, Docker",
    "candidate_name": "Иван Петров"
  }'
```

### Ранжирование резюме

```bash
curl -X POST "http://localhost:8000/ranking/single/" \
  -H "Content-Type: application/json" \
  -d '{
    "keywords": ["python", "fastapi", "postgresql", "docker"],
    "resume_id": 1
  }'
```

### Пакетное ранжирование

```bash
curl -X POST "http://localhost:8000/ranking/batch/" \
  -H "Content-Type: application/json" \
  -d '["python", "sql", "docker"]'
```

### Загрузка файла резюме

```bash
curl -X POST "http://localhost:8000/resumes/upload/" \
  -F "file=@resume.txt" \
  -F "title=Загруженное резюме" \
  -F "candidate_name=Мария Иванова"
```

## Алгоритм ранжирования

Система использует сопоставление ключевых слов со следующими возможностями:

- Сопоставление без учета регистра
- Нормализация и очистка текста
- Отслеживание позиций найденных ключевых слов
- Расчет плотности совпадений
- Оценка на основе наличия ключевых слов

## Тестирование

```bash
# Запуск всех тестов
pytest

# Запуск с подробным выводом
pytest -v

# Запуск конкретного класса тестов
pytest test_api.py::TestRanking
```

## Переменные окружения

```bash
DATABASE_URL=postgresql://ranker_user:ranker_password@localhost:5432/resume_ranker_db
```

## Структура проекта

```
resume-ranker/
├── main.py              # FastAPI приложение
├── models.py            # SQLAlchemy модели
├── schemas.py           # Pydantic схемы
├── database.py          # Конфигурация базы данных
├── text_processor.py    # Логика обработки текста
├── requirements.txt     # Python зависимости
├── docker-compose.yml   # Docker сервисы
├── Dockerfile          # Контейнер приложения
├── test_api.py         # API тесты
└── README.md           # Документация
```

## Лицензия

MIT License
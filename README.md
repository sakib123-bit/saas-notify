# 📬 SaaS Notification System

A production-ready REST API for managing multi-channel notifications — built with **FastAPI**, **PostgreSQL**, and **AWS SES/SQS-ready** architecture.

## 🚀 Features

- **Template Management** — Create, version, and manage reusable notification templates with variable substitution
- **Email Queuing** — Async queue-based email delivery with priority levels and scheduling
- **Delivery Tracking** — Real-time status tracking (queued → sent → delivered / failed)
- **Retry Logic** — Configurable retry policies with exponential backoff for failed notifications
- **Bulk Notifications** — Send to multiple recipients with per-recipient variable injection
- **Analytics Endpoints** — Delivery rates, failure breakdown, and per-template stats
- **Multi-tenant Ready** — Organization-scoped notifications for SaaS use cases

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI (Python 3.11) |
| Database | PostgreSQL 15 + SQLAlchemy 2.0 |
| Migrations | Alembic |
| Queue | AWS SQS (mocked locally via LocalStack) |
| Email Provider | AWS SES (swappable via provider abstraction) |
| Validation | Pydantic v2 |
| Testing | Pytest + pytest-asyncio |
| Containerization | Docker + Docker Compose |

## 📁 Project Structure

```
saas-notify/
├── app/
│   ├── api/v1/endpoints/       # Route handlers
│   │   ├── notifications.py
│   │   ├── templates.py
│   │   └── analytics.py
│   ├── core/                   # Config, security, dependencies
│   │   ├── config.py
│   │   └── dependencies.py
│   ├── models/                 # SQLAlchemy ORM models
│   │   ├── notification.py
│   │   └── template.py
│   ├── schemas/                # Pydantic request/response schemas
│   │   ├── notification.py
│   │   └── template.py
│   ├── services/               # Business logic layer
│   │   ├── notification_service.py
│   │   ├── template_service.py
│   │   └── email_provider.py
│   └── db/                     # Database session + base
│       └── session.py
├── tests/                      # Full test suite
├── scripts/                    # DB seed, queue worker scripts
├── alembic/                    # DB migrations
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## ⚡ Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/yourusername/saas-notify.git
cd saas-notify
cp .env.example .env
```

### 2. Run with Docker

```bash
docker-compose up --build
```

API will be available at `http://localhost:8000`
Interactive docs at `http://localhost:8000/docs`

### 3. Run locally (without Docker)

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run migrations
alembic upgrade head

# Start server
uvicorn app.main:app --reload
```

## 📡 API Overview

### Templates
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/templates/` | Create a notification template |
| `GET` | `/api/v1/templates/` | List all templates |
| `GET` | `/api/v1/templates/{id}` | Get template by ID |
| `PUT` | `/api/v1/templates/{id}` | Update template |
| `DELETE` | `/api/v1/templates/{id}` | Soft delete template |

### Notifications
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/notifications/send` | Send a single notification |
| `POST` | `/api/v1/notifications/bulk` | Bulk send to multiple recipients |
| `GET` | `/api/v1/notifications/{id}/status` | Get delivery status |
| `GET` | `/api/v1/notifications/` | List notifications with filters |
| `POST` | `/api/v1/notifications/{id}/retry` | Manually retry failed notification |

### Analytics
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/analytics/summary` | Overall delivery stats |
| `GET` | `/api/v1/analytics/templates/{id}/stats` | Per-template performance |
| `GET` | `/api/v1/analytics/failures` | Failure breakdown by reason |

## 🧪 Running Tests

```bash
pytest tests/ -v --cov=app --cov-report=term-missing
```

## 🔧 Environment Variables

```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/saas_notify
AWS_REGION=ap-south-1
AWS_SES_SENDER=no-reply@yourdomain.com
AWS_SQS_QUEUE_URL=https://sqs.ap-south-1.amazonaws.com/...
ENVIRONMENT=development
SECRET_KEY=your-secret-key
```

## 🏗️ Architecture Decisions

- **Provider Abstraction** — Email provider is behind an interface, making it trivial to swap SES for SendGrid, Mailgun, etc.
- **Async First** — All DB operations use `asyncpg` for non-blocking I/O
- **Strategy Pattern** — Retry policies implemented as pluggable strategies
- **Soft Deletes** — Templates are never hard-deleted to preserve notification history integrity

## 📄 License

MIT

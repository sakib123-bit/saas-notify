from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.endpoints import templates, notifications, analytics

app = FastAPI(
    title=settings.APP_NAME,
    description="""
## SaaS Notification System

A production-ready API for managing multi-channel notifications with:

- 📝 **Template Management** with variable substitution
- 📬 **Email Queuing** with priority levels
- 🔄 **Retry Logic** with exponential backoff
- 📦 **Bulk Sending** with per-recipient variable injection
- 📊 **Analytics** — delivery rates, failure breakdown
- 🏢 **Multi-tenant** support via organization scoping

Built with FastAPI, PostgreSQL, SQLAlchemy 2.0, and AWS SES/SQS.
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(templates.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "status": "healthy",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}

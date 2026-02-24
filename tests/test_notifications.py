"""
Test suite for SaaS Notification System.
Uses pytest-asyncio with an in-memory SQLite DB for fast, isolated tests.
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import event

from app.db.session import Base
from app.models.notification import Template, Notification, NotificationStatus
from app.services.template_service import TemplateService, TemplateNotFoundError, TemplateDuplicateError
from app.services.notification_service import NotificationService
from app.schemas.notification import (
    TemplateCreate,
    TemplateUpdate,
    NotificationSendRequest,
    BulkNotificationRequest,
    BulkRecipient,
)
from app.services.email_provider import MockEmailProvider, SendResult


# ─── Fixtures ────────────────────────────────────────────────────────────────

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def db():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


def make_template_data(**kwargs) -> TemplateCreate:
    defaults = dict(
        name="welcome_email",
        subject="Welcome {{name}}!",
        body_html="<p>Hello {{name}}, welcome to {{company}}!</p>",
        body_text="Hello {{name}}, welcome to {{company}}!",
        variables=["name", "company"],
    )
    defaults.update(kwargs)
    return TemplateCreate(**defaults)


# ─── Template Service Tests ───────────────────────────────────────────────────

class TestTemplateService:

    @pytest.mark.asyncio
    async def test_create_template(self, db):
        service = TemplateService(db)
        template = await service.create(make_template_data())
        assert template.name == "welcome_email"
        assert template.version == 1
        assert template.is_active is True
        assert template.deleted_at is None

    @pytest.mark.asyncio
    async def test_create_duplicate_raises(self, db):
        service = TemplateService(db)
        await service.create(make_template_data())
        with pytest.raises(TemplateDuplicateError):
            await service.create(make_template_data())

    @pytest.mark.asyncio
    async def test_get_by_name(self, db):
        service = TemplateService(db)
        await service.create(make_template_data())
        template = await service.get_by_name("welcome_email")
        assert template.name == "welcome_email"

    @pytest.mark.asyncio
    async def test_get_nonexistent_raises(self, db):
        service = TemplateService(db)
        with pytest.raises(TemplateNotFoundError):
            await service.get_by_name("nonexistent")

    @pytest.mark.asyncio
    async def test_update_increments_version(self, db):
        service = TemplateService(db)
        template = await service.create(make_template_data())
        updated = await service.update(template.id, TemplateUpdate(subject="New subject"))
        assert updated.version == 2
        assert updated.subject == "New subject"

    @pytest.mark.asyncio
    async def test_soft_delete(self, db):
        service = TemplateService(db)
        template = await service.create(make_template_data())
        await service.soft_delete(template.id)
        with pytest.raises(TemplateNotFoundError):
            await service.get_by_id(template.id)

    @pytest.mark.asyncio
    async def test_render_substitutes_variables(self, db):
        service = TemplateService(db)
        template = await service.create(make_template_data())
        subject, html, text = service.render(template, {"name": "Sakib", "company": "Acme"})
        assert "Sakib" in subject
        assert "Sakib" in html
        assert "Acme" in html

    @pytest.mark.asyncio
    async def test_list_returns_all(self, db):
        service = TemplateService(db)
        await service.create(make_template_data(name="t1"))
        await service.create(make_template_data(name="t2"))
        templates, total = await service.list()
        assert total == 2


# ─── Notification Service Tests ───────────────────────────────────────────────

class TestNotificationService:

    @pytest.mark.asyncio
    async def test_send_without_template(self, db):
        with patch("app.services.notification_service.get_email_provider") as mock_provider:
            mock_email = MockEmailProvider()
            mock_provider.return_value = mock_email

            service = NotificationService(db)
            notification = await service.send(NotificationSendRequest(
                recipient_email="test@example.com",
                subject="Hello",
                body_html="<p>Hello world</p>",
            ))
            assert notification.recipient_email == "test@example.com"
            assert notification.status in (NotificationStatus.SENT, NotificationStatus.QUEUED)

    @pytest.mark.asyncio
    async def test_send_with_template(self, db):
        template_service = TemplateService(db)
        await template_service.create(make_template_data())

        with patch("app.services.notification_service.get_email_provider") as mock_provider:
            mock_provider.return_value = MockEmailProvider()
            service = NotificationService(db)
            notification = await service.send(NotificationSendRequest(
                recipient_email="user@example.com",
                template_name="welcome_email",
                variables={"name": "Sakib", "company": "Acme"},
            ))
            assert "Sakib" in notification.subject

    @pytest.mark.asyncio
    async def test_bulk_send(self, db):
        template_service = TemplateService(db)
        await template_service.create(make_template_data())

        with patch("app.services.notification_service.get_email_provider") as mock_provider:
            mock_provider.return_value = MockEmailProvider()
            service = NotificationService(db)
            result = await service.bulk_send(BulkNotificationRequest(
                template_name="welcome_email",
                recipients=[
                    BulkRecipient(email="a@example.com", variables={"name": "Alice", "company": "Acme"}),
                    BulkRecipient(email="b@example.com", variables={"name": "Bob", "company": "Acme"}),
                ],
            ))
            assert result.total == 2
            assert len(result.notification_ids) == 2

    @pytest.mark.asyncio
    async def test_retry_failed_notification(self, db):
        with patch("app.services.notification_service.get_email_provider") as mock_provider:
            # First call fails, second succeeds
            mock = MagicMock()
            mock.send = AsyncMock(side_effect=[
                SendResult(success=False, error="Timeout"),
                SendResult(success=True, provider_message_id="msg-123"),
            ])
            mock_provider.return_value = mock

            service = NotificationService(db)
            notification = await service.send(NotificationSendRequest(
                recipient_email="retry@example.com",
                subject="Retry test",
                body_html="<p>Retry</p>",
                priority="normal",
            ))

            # Force to failed state for retry test
            notification.status = NotificationStatus.FAILED
            notification.retry_count = 1
            await db.flush()

            retried = await service.retry(notification.id)
            assert retried is not None

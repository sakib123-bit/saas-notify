import uuid
import asyncio
from datetime import datetime
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
import logging

from app.models.notification import Notification, NotificationStatus, NotificationPriority
from app.schemas.notification import (
    NotificationSendRequest,
    BulkNotificationRequest,
    BulkNotificationResponse,
)
from app.services.template_service import TemplateService
from app.services.email_provider import get_email_provider, EmailMessage
from app.core.config import settings

logger = logging.getLogger(__name__)


class NotificationService:

    def __init__(self, db: AsyncSession):
        self.db = db
        self.template_service = TemplateService(db)
        self.email_provider = get_email_provider()

    async def send(self, request: NotificationSendRequest) -> Notification:
        subject, body_html, body_text = await self._resolve_content(request)

        notification = Notification(
            recipient_email=request.recipient_email,
            recipient_name=request.recipient_name,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            variables=request.variables,
            priority=NotificationPriority(request.priority),
            status=NotificationStatus.QUEUED,
            scheduled_at=request.scheduled_at,
            organization_id=request.organization_id,
            metadata=request.metadata,
        )
        self.db.add(notification)
        await self.db.flush()

        # Send immediately if not scheduled
        if not request.scheduled_at:
            await self._dispatch(notification)

        return notification

    async def bulk_send(self, request: BulkNotificationRequest) -> BulkNotificationResponse:
        template = await self.template_service.get_by_name(
            request.template_name, request.organization_id
        )

        notification_ids = []
        failed = 0

        for recipient in request.recipients:
            merged_vars = {**request.global_variables, **recipient.variables}
            subject, body_html, body_text = self.template_service.render(template, merged_vars)

            notification = Notification(
                template_id=template.id,
                recipient_email=recipient.email,
                recipient_name=recipient.name,
                subject=subject,
                body_html=body_html,
                body_text=body_text,
                variables=merged_vars,
                priority=NotificationPriority(request.priority),
                status=NotificationStatus.QUEUED,
                scheduled_at=request.scheduled_at,
                organization_id=request.organization_id,
            )
            self.db.add(notification)
            notification_ids.append(notification.id)

        await self.db.flush()

        # Dispatch all (in parallel for high priority)
        if not request.scheduled_at:
            tasks = [self._dispatch(n) for n in await self._get_by_ids(notification_ids)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            failed = sum(1 for r in results if isinstance(r, Exception))

        return BulkNotificationResponse(
            total=len(request.recipients),
            queued=len(notification_ids) - failed,
            failed=failed,
            notification_ids=notification_ids,
        )

    async def retry(self, notification_id: uuid.UUID) -> Notification:
        notification = await self._get_by_id(notification_id)

        if notification.status not in (NotificationStatus.FAILED,):
            raise ValueError("Only failed notifications can be retried")

        if notification.retry_count >= notification.max_retries:
            raise ValueError(f"Max retries ({notification.max_retries}) exceeded")

        notification.status = NotificationStatus.QUEUED
        await self.db.flush()
        await self._dispatch(notification)
        return notification

    async def get_status(self, notification_id: uuid.UUID) -> Notification:
        return await self._get_by_id(notification_id)

    async def list(
        self,
        status: str | None = None,
        org_id: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Notification], int]:
        query = select(Notification)
        if status:
            query = query.where(Notification.status == NotificationStatus(status))
        if org_id:
            query = query.where(Notification.organization_id == org_id)

        count_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar()

        result = await self.db.execute(
            query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
        )
        return result.scalars().all(), total

    # ─── Private ──────────────────────────────────────────────────────────────

    async def _dispatch(self, notification: Notification) -> None:
        notification.status = NotificationStatus.SENDING

        message = EmailMessage(
            to_email=notification.recipient_email,
            to_name=notification.recipient_name,
            subject=notification.subject,
            body_html=notification.body_html,
            body_text=notification.body_text,
            from_email=settings.AWS_SES_SENDER,
        )

        result = await self.email_provider.send(message)

        if result.success:
            notification.status = NotificationStatus.SENT
            notification.sent_at = datetime.utcnow()
            notification.provider_message_id = result.provider_message_id
            logger.info(f"Notification {notification.id} sent successfully")
        else:
            await self._handle_failure(notification, result.error)

        await self.db.flush()

    async def _handle_failure(self, notification: Notification, error: str | None) -> None:
        notification.retry_count += 1
        notification.last_error = error

        if notification.retry_count >= notification.max_retries:
            notification.status = NotificationStatus.FAILED
            notification.failed_at = datetime.utcnow()
            logger.error(f"Notification {notification.id} permanently failed after {notification.retry_count} retries")
        else:
            # Exponential backoff: schedule retry
            backoff = settings.RETRY_BACKOFF_BASE ** notification.retry_count
            notification.status = NotificationStatus.QUEUED
            logger.warning(
                f"Notification {notification.id} failed (attempt {notification.retry_count}), "
                f"retrying in {backoff}s"
            )
            await asyncio.sleep(backoff)
            await self._dispatch(notification)

    async def _resolve_content(self, request: NotificationSendRequest) -> tuple[str, str, str | None]:
        if request.template_name:
            template = await self.template_service.get_by_name(
                request.template_name, request.organization_id
            )
            return self.template_service.render(template, request.variables)

        if not request.subject or not request.body_html:
            raise ValueError("Either template_name or subject+body_html must be provided")

        return request.subject, request.body_html, request.body_text

    async def _get_by_id(self, notification_id: uuid.UUID) -> Notification:
        result = await self.db.execute(
            select(Notification).where(Notification.id == notification_id)
        )
        notification = result.scalar_one_or_none()
        if not notification:
            raise ValueError(f"Notification {notification_id} not found")
        return notification

    async def _get_by_ids(self, ids: list[uuid.UUID]) -> list[Notification]:
        result = await self.db.execute(
            select(Notification).where(Notification.id.in_(ids))
        )
        return result.scalars().all()

import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.notification import (
    NotificationSendRequest,
    BulkNotificationRequest,
    BulkNotificationResponse,
    NotificationStatusResponse,
)
from app.services.notification_service import NotificationService
from app.services.template_service import TemplateNotFoundError

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.post("/send", response_model=NotificationStatusResponse, status_code=201)
async def send_notification(
    request: NotificationSendRequest,
    db: AsyncSession = Depends(get_db),
):
    service = NotificationService(db)
    try:
        notification = await service.send(request)
        return notification
    except TemplateNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/bulk", response_model=BulkNotificationResponse, status_code=201)
async def bulk_send(
    request: BulkNotificationRequest,
    db: AsyncSession = Depends(get_db),
):
    service = NotificationService(db)
    try:
        return await service.bulk_send(request)
    except TemplateNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{notification_id}/status", response_model=NotificationStatusResponse)
async def get_status(
    notification_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    service = NotificationService(db)
    try:
        return await service.get_status(notification_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Notification not found")


@router.get("/", response_model=dict)
async def list_notifications(
    status: str | None = Query(None, description="Filter by status"),
    org_id: str | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    service = NotificationService(db)
    notifications, total = await service.list(status=status, org_id=org_id, skip=skip, limit=limit)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [NotificationStatusResponse.model_validate(n) for n in notifications],
    }


@router.post("/{notification_id}/retry", response_model=NotificationStatusResponse)
async def retry_notification(
    notification_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    service = NotificationService(db)
    try:
        return await service.retry(notification_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

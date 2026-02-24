import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case

from app.db.session import get_db
from app.models.notification import Notification, NotificationStatus, Template
from app.schemas.notification import DeliverySummary, TemplateStats, FailureBreakdown

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=DeliverySummary)
async def delivery_summary(
    org_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(
        func.count().label("total"),
        func.sum(case((Notification.status == NotificationStatus.DELIVERED, 1), else_=0)).label("delivered"),
        func.sum(case((Notification.status == NotificationStatus.FAILED, 1), else_=0)).label("failed"),
        func.sum(case((Notification.status == NotificationStatus.QUEUED, 1), else_=0)).label("queued"),
    ).select_from(Notification)

    if org_id:
        query = query.where(Notification.organization_id == org_id)

    result = await db.execute(query)
    row = result.one()

    total = row.total or 0
    delivered = row.delivered or 0
    failed = row.failed or 0
    queued = row.queued or 0

    return DeliverySummary(
        total_sent=total,
        delivered=delivered,
        failed=failed,
        queued=queued,
        delivery_rate=round(delivered / total * 100, 2) if total else 0.0,
        failure_rate=round(failed / total * 100, 2) if total else 0.0,
    )


@router.get("/templates/{template_id}/stats", response_model=TemplateStats)
async def template_stats(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    template_result = await db.execute(
        select(Template).where(Template.id == template_id)
    )
    template = template_result.scalar_one_or_none()
    if not template:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Template not found")

    stats_result = await db.execute(
        select(
            func.count().label("total"),
            func.sum(case((Notification.status == NotificationStatus.DELIVERED, 1), else_=0)).label("delivered"),
            func.sum(case((Notification.status == NotificationStatus.FAILED, 1), else_=0)).label("failed"),
            func.avg(Notification.retry_count).label("avg_retries"),
        ).where(Notification.template_id == template_id)
    )
    row = stats_result.one()
    total = row.total or 0
    delivered = row.delivered or 0

    return TemplateStats(
        template_id=template_id,
        template_name=template.name,
        total_sent=total,
        delivered=delivered,
        failed=row.failed or 0,
        avg_retries=round(float(row.avg_retries or 0), 2),
        delivery_rate=round(delivered / total * 100, 2) if total else 0.0,
    )


@router.get("/failures", response_model=list[FailureBreakdown])
async def failure_breakdown(
    org_id: str | None = Query(None),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Returns top failure reasons grouped by last_error."""
    query = (
        select(
            Notification.last_error.label("reason"),
            func.count().label("count"),
        )
        .where(
            Notification.status == NotificationStatus.FAILED,
            Notification.last_error.isnot(None),
        )
        .group_by(Notification.last_error)
        .order_by(func.count().desc())
        .limit(limit)
    )
    if org_id:
        query = query.where(Notification.organization_id == org_id)

    result = await db.execute(query)
    rows = result.all()

    total_failures = sum(r.count for r in rows)
    return [
        FailureBreakdown(
            reason=r.reason,
            count=r.count,
            percentage=round(r.count / total_failures * 100, 2) if total_failures else 0.0,
        )
        for r in rows
    ]

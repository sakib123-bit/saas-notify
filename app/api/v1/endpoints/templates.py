import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.notification import TemplateCreate, TemplateUpdate, TemplateResponse
from app.services.template_service import TemplateService, TemplateNotFoundError, TemplateDuplicateError

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.post("/", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    data: TemplateCreate,
    db: AsyncSession = Depends(get_db),
):
    service = TemplateService(db)
    try:
        template = await service.create(data)
        return template
    except TemplateDuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/", response_model=dict)
async def list_templates(
    org_id: str | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    service = TemplateService(db)
    templates, total = await service.list(org_id=org_id, skip=skip, limit=limit)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [TemplateResponse.model_validate(t) for t in templates],
    }


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    service = TemplateService(db)
    try:
        return await service.get_by_id(template_id)
    except TemplateNotFoundError:
        raise HTTPException(status_code=404, detail="Template not found")


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    data: TemplateUpdate,
    db: AsyncSession = Depends(get_db),
):
    service = TemplateService(db)
    try:
        return await service.update(template_id, data)
    except TemplateNotFoundError:
        raise HTTPException(status_code=404, detail="Template not found")


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    service = TemplateService(db)
    try:
        await service.soft_delete(template_id)
    except TemplateNotFoundError:
        raise HTTPException(status_code=404, detail="Template not found")

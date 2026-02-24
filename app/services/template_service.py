import uuid
from datetime import datetime
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models.notification import Template
from app.schemas.notification import TemplateCreate, TemplateUpdate


class TemplateNotFoundError(Exception):
    pass


class TemplateDuplicateError(Exception):
    pass


class TemplateService:

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, data: TemplateCreate) -> Template:
        template = Template(
            name=data.name,
            subject=data.subject,
            body_html=data.body_html,
            body_text=data.body_text,
            variables=data.variables,
            organization_id=data.organization_id,
        )
        self.db.add(template)
        try:
            await self.db.flush()
        except IntegrityError:
            await self.db.rollback()
            raise TemplateDuplicateError(f"Template '{data.name}' already exists")
        return template

    async def get_by_id(self, template_id: uuid.UUID) -> Template:
        result = await self.db.execute(
            select(Template).where(
                Template.id == template_id,
                Template.deleted_at.is_(None)
            )
        )
        template = result.scalar_one_or_none()
        if not template:
            raise TemplateNotFoundError(f"Template {template_id} not found")
        return template

    async def get_by_name(self, name: str, org_id: str | None = None) -> Template:
        query = select(Template).where(
            Template.name == name,
            Template.deleted_at.is_(None),
            Template.is_active.is_(True),
        )
        if org_id:
            query = query.where(Template.organization_id == org_id)

        result = await self.db.execute(query)
        template = result.scalar_one_or_none()
        if not template:
            raise TemplateNotFoundError(f"Template '{name}' not found")
        return template

    async def list(
        self,
        org_id: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Template], int]:
        query = select(Template).where(Template.deleted_at.is_(None))
        if org_id:
            query = query.where(Template.organization_id == org_id)

        count_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar()

        result = await self.db.execute(
            query.order_by(Template.created_at.desc()).offset(skip).limit(limit)
        )
        return result.scalars().all(), total

    async def update(self, template_id: uuid.UUID, data: TemplateUpdate) -> Template:
        template = await self.get_by_id(template_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(template, field, value)
        if update_data:
            template.version += 1
            template.updated_at = datetime.utcnow()
        await self.db.flush()
        return template

    async def soft_delete(self, template_id: uuid.UUID) -> None:
        template = await self.get_by_id(template_id)
        template.deleted_at = datetime.utcnow()
        template.is_active = False
        await self.db.flush()

    def render(self, template: Template, variables: dict[str, Any]) -> tuple[str, str, str | None]:
        """
        Render template subject, body_html, body_text with variable substitution.
        Returns (subject, body_html, body_text).
        """
        subject = self._substitute(template.subject, variables)
        body_html = self._substitute(template.body_html, variables)
        body_text = self._substitute(template.body_text, variables) if template.body_text else None
        return subject, body_html, body_text

    @staticmethod
    def _substitute(text: str, variables: dict[str, Any]) -> str:
        """Simple {{variable}} substitution."""
        for key, value in variables.items():
            text = text.replace(f"{{{{{key}}}}}", str(value))
        return text

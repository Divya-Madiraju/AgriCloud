"""Modules 19 & 27: AI Agricultural Assistant (RAG), Knowledge Management & Holistic Recommendations."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.db.models.iam import User
from backend.app.db.models.platform import KnowledgeArticle, TenantKnowledgeDoc
from backend.app.db.session import get_db
from backend.app.schemas.domain import AssistantQueryRequest
from backend.app.services.rag_service import answer_agronomic_query, ingest_tenant_knowledge_doc
from backend.app.services.recommendation_service import generate_holistic_recommendations

router = APIRouter(tags=["19 & 27. AI Assistant, Knowledge Base & Recommendations"])


class TenantDocIngestRequest(BaseModel):
    slug: str = PydanticField(..., min_length=2, max_length=120)
    title: str = PydanticField(..., min_length=3, max_length=200)
    category: str = PydanticField(default="agronomy_sop", max_length=64)
    source_name: str = PydanticField(default="verified_agronomy_sop", max_length=160)
    content: str = PydanticField(..., min_length=15)
    tags: List[str] = PydanticField(default_factory=list)


@router.post("/assistant/query")
def query_ai_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Answer agronomic queries grounded in KB + tenant docs + live field context with safe abstention."""
    return answer_agronomic_query(
        db=db,
        tenant_id=current_user.tenant_id,
        question=payload.question,
        field_id=payload.field_id,
        user_role=current_user.role_name,
    )


@router.post("/assistant/ingest", status_code=status.HTTP_201_CREATED)
def ingest_knowledge_document(
    payload: TenantDocIngestRequest,
    current_user: User = Depends(require_roles("admin", "agronomist", "researcher")),
    db: Session = Depends(get_db),
) -> dict:
    """Ingest a verified, tenant-isolated agronomic knowledge document for RAG retrieval."""
    doc = ingest_tenant_knowledge_doc(
        db=db,
        tenant_id=current_user.tenant_id,
        slug=payload.slug,
        title=payload.title,
        category=payload.category,
        content=payload.content,
        tags=payload.tags,
        source_name=payload.source_name,
        verified_by=current_user.email,
    )
    return {
        "id": doc.id,
        "slug": doc.slug,
        "title": doc.title,
        "category": doc.category,
        "source_name": doc.source_name,
        "verified_by": doc.verified_by,
        "is_verified": doc.is_verified,
    }


@router.get("/assistant/tenant-docs")
def list_tenant_knowledge_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    """List verified tenant-scoped knowledge documents."""
    docs = (
        db.query(TenantKnowledgeDoc)
        .filter(TenantKnowledgeDoc.tenant_id == current_user.tenant_id)
        .order_by(TenantKnowledgeDoc.created_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "slug": d.slug,
            "title": d.title,
            "category": d.category,
            "source_name": d.source_name,
            "verified_by": d.verified_by,
            "content": d.content,
            "tags": d.tags,
        }
        for d in docs
    ]


@router.get("/knowledge/articles")
def list_knowledge_articles(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list:
    q = db.query(KnowledgeArticle)
    if category:
        q = q.filter(KnowledgeArticle.category == category)
    return [
        {
            "id": a.id,
            "slug": a.slug,
            "title": a.title,
            "category": a.category,
            "language": a.language,
            "content": a.content,
            "tags": a.tags,
        }
        for a in q.all()
    ]


@router.get("/recommendations/holistic/{field_id}")
def get_holistic_recommendations(
    field_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Generate 6-domain AI recommendations with evidence, confidence, assumptions & limitations."""
    try:
        return generate_holistic_recommendations(
            db=db,
            tenant_id=current_user.tenant_id,
            field_id=field_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

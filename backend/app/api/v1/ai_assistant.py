"""Modules 19 & 27: AI Agricultural Assistant (RAG) & Knowledge Management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.models.iam import User
from backend.app.db.models.platform import KnowledgeArticle
from backend.app.db.session import get_db
from backend.app.schemas.domain import AssistantQueryRequest
from backend.app.services.rag_service import answer_agronomic_query

router = APIRouter(tags=["19 & 27. AI Assistant & Knowledge Base"])


@router.post("/assistant/query")
def query_ai_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Answer agronomic queries grounded in Knowledge Base (TF-IDF RAG) and live farm context."""
    return answer_agronomic_query(
        db=db,
        tenant_id=current_user.tenant_id,
        question=payload.question,
        field_id=payload.field_id,
    )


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

"""RAG Agronomic Knowledge Retrieval & Grounded AI Assistant Service."""

from __future__ import annotations

from typing import Any, Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Field, SoilSample
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import KnowledgeArticle


def answer_agronomic_query(
    db: Session,
    tenant_id: str,
    question: str,
    field_id: str | None = None,
) -> Dict[str, Any]:
    """Retrieve matching KB articles using TF-IDF similarity and ground advice with live field data."""
    articles: List[KnowledgeArticle] = db.query(KnowledgeArticle).all()
    citations: List[Dict[str, Any]] = []

    if articles:
        corpus = [f"{a.title} {' '.join(a.tags)} {a.content}" for a in articles]
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform(corpus + [question])
        sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        ranked = sims.argsort()[::-1][:3]
        for idx in ranked:
            if sims[idx] > 0.02:
                art = articles[int(idx)]
                citations.append(
                    {
                        "slug": art.slug,
                        "title": art.title,
                        "category": art.category,
                        "relevance_score": round(float(sims[idx]), 4),
                        "excerpt": art.content,
                    }
                )

    context_notes: List[str] = []
    if field_id:
        field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == tenant_id).first()
        if field:
            context_notes.append(
                f"Field '{field.name}' ({field.area_hectares} ha, soil={field.soil_type}, crop={field.current_crop or 'unassigned'})."
            )
            latest_soil = (
                db.query(SoilSample)
                .filter(SoilSample.field_id == field.id, SoilSample.tenant_id == tenant_id)
                .order_by(SoilSample.sampled_at.desc())
                .first()
            )
            if latest_soil:
                context_notes.append(
                    f"Latest soil test: N={latest_soil.nitrogen_n}, P={latest_soil.phosphorus_p}, K={latest_soil.potassium_k}, pH={latest_soil.ph}, moisture={latest_soil.moisture_pct}%, fertility={latest_soil.fertility_class}."
                )

    latest_weather = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.tenant_id == tenant_id)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )
    if latest_weather:
        context_notes.append(
            f"Recent weather ({latest_weather.region}): {latest_weather.temperature_c}C, humidity {latest_weather.humidity_pct}%, rainfall {latest_weather.rainfall_mm}mm, risk={latest_weather.risk_type} ({latest_weather.risk_level})."
        )

    parts = []
    if context_notes:
        parts.append("Farm Context: " + " ".join(context_notes))
    if citations:
        parts.append("Agronomic Guidance: " + " ".join(c["excerpt"] for c in citations[:2]))
    else:
        parts.append(
            "Agronomic Guidance: Ensure soil NPK and pH diagnostics are up to date, schedule irrigation based on ET0, and scout weekly for foliar stress."
        )

    return {
        "question": question,
        "answer": "\n\n".join(parts),
        "citations": citations,
        "field_context_used": bool(field_id and context_notes),
    }

"""RAG Agronomic Knowledge Retrieval, Tenant Doc Ingestion & Grounded AI Assistant Service."""

from __future__ import annotations

from typing import Any, Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Field, SoilSample
from backend.app.db.models.intelligence import MarketPrice, SatelliteObservation
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import KnowledgeArticle, TenantKnowledgeDoc
from data_engineering.feature_store.store import get_online_features

AGRI_DOMAIN_KEYWORDS = {
    "crop",
    "soil",
    "nitrogen",
    "phosphorus",
    "potassium",
    "npk",
    "ph",
    "irrigation",
    "water",
    "drip",
    "et0",
    "yield",
    "harvest",
    "disease",
    "blight",
    "mildew",
    "rust",
    "chlorosis",
    "pest",
    "aphid",
    "wheat",
    "rice",
    "maize",
    "tomato",
    "soybean",
    "cotton",
    "fertilizer",
    "ndvi",
    "satellite",
    "weather",
    "drought",
    "frost",
    "flood",
    "farm",
    "field",
    "moisture",
    "compost",
    "mulch",
    "seed",
    "agronomy",
    "price",
    "commodity",
    "profit",
    "sensor",
}

UNSAFE_OR_OUT_OF_DOMAIN_CUES = {
    "bitcoin",
    "crypto",
    "cryptocurrency",
    "password",
    "medical",
    "prescription drug",
    "diagnose human",
    "stock market options",
    "drop table",
    "sql injection",
}


def ingest_tenant_knowledge_doc(
    db: Session,
    tenant_id: str,
    slug: str,
    title: str,
    category: str,
    content: str,
    tags: List[str] | None = None,
    source_name: str = "verified_agronomy_sop",
    verified_by: str = "agronomist",
) -> TenantKnowledgeDoc:
    """Ingest or update a tenant-isolated verified agricultural knowledge document."""
    existing = (
        db.query(TenantKnowledgeDoc)
        .filter(TenantKnowledgeDoc.tenant_id == tenant_id, TenantKnowledgeDoc.slug == slug)
        .first()
    )
    if existing:
        existing.title = title
        existing.category = category
        existing.content = content
        existing.tags = list(tags or [])
        existing.source_name = source_name
        existing.verified_by = verified_by
        db.commit()
        db.refresh(existing)
        return existing

    doc = TenantKnowledgeDoc(
        tenant_id=tenant_id,
        slug=slug,
        title=title,
        category=category,
        content=content,
        tags=list(tags or []),
        source_name=source_name,
        verified_by=verified_by,
        is_verified=True,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def answer_agronomic_query(
    db: Session,
    tenant_id: str,
    question: str,
    field_id: str | None = None,
    user_role: str = "farmer",
) -> Dict[str, Any]:
    """Retrieve matching global + tenant KB docs via TF-IDF, ground with live field data, and abstain safely when off-topic."""
    q_clean = (question or "").strip()
    q_lower = q_clean.lower()

    if len(q_clean) < 4:
        return {
            "question": question,
            "answer": "Please provide a specific agricultural question (crop health, soil NPK, irrigation, weather risk, or farm analytics).",
            "citations": [],
            "sources": [],
            "confidence": 0.0,
            "abstained": True,
            "abstention_reason": "Query too short for reliable agronomic grounding.",
            "field_context_used": False,
        }

    # Retrieve global verified articles + tenant-scoped verified docs
    global_articles: List[KnowledgeArticle] = db.query(KnowledgeArticle).all()
    tenant_docs: List[TenantKnowledgeDoc] = (
        db.query(TenantKnowledgeDoc)
        .filter(TenantKnowledgeDoc.tenant_id == tenant_id, TenantKnowledgeDoc.is_verified.is_(True))
        .all()
    )

    combined_docs: List[Dict[str, Any]] = [
        {
            "slug": a.slug,
            "title": a.title,
            "category": a.category,
            "source_type": "global_kb",
            "source_name": "AgriCloud Agronomy KB",
            "text": f"{a.title} {' '.join(a.tags)} {a.content}",
            "content": a.content,
        }
        for a in global_articles
    ] + [
        {
            "slug": d.slug,
            "title": d.title,
            "category": d.category,
            "source_type": "tenant_kb",
            "source_name": d.source_name,
            "text": f"{d.title} {' '.join(d.tags)} {d.content}",
            "content": d.content,
        }
        for d in tenant_docs
    ]

    citations: List[Dict[str, Any]] = []
    max_sim = 0.0
    if combined_docs:
        corpus = [d["text"] for d in combined_docs]
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform(corpus + [q_clean])
        sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        max_sim = float(sims.max()) if len(sims) > 0 else 0.0
        ranked = sims.argsort()[::-1][:3]
        for idx in ranked:
            score = float(sims[idx])
            if score > 0.03:
                d = combined_docs[int(idx)]
                citations.append(
                    {
                        "slug": d["slug"],
                        "title": d["title"],
                        "category": d["category"],
                        "source_type": d["source_type"],
                        "source_name": d["source_name"],
                        "relevance_score": round(score, 4),
                        "excerpt": d["content"],
                    }
                )

    has_agri_token = any(kw in q_lower for kw in AGRI_DOMAIN_KEYWORDS)
    has_out_of_domain_cue = any(cue in q_lower for cue in UNSAFE_OR_OUT_OF_DOMAIN_CUES)

    # Safe abstention when query is out-of-domain or has neither KB relevance nor agronomic terms
    if has_out_of_domain_cue or (not has_agri_token and max_sim < 0.06):
        return {
            "question": question,
            "answer": (
                "I cannot safely answer this query because it falls outside AgriCloud's verified agricultural "
                "and farm intelligence knowledge scope. Please ask about crops, soil nutrients, irrigation, "
                "plant pathology, satellite/IoT field telemetry, or farm economics."
            ),
            "citations": [],
            "sources": [],
            "confidence": 0.0,
            "abstained": True,
            "abstention_reason": "Unsupported or out-of-domain query detected; safely abstained to prevent ungrounded claims.",
            "field_context_used": False,
        }

    context_notes: List[str] = []
    telemetry_sources: List[str] = []
    if field_id:
        field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == tenant_id).first()
        if field:
            context_notes.append(
                f"Field '{field.name}' ({field.area_hectares} ha, soil={field.soil_type}, crop={field.current_crop or 'unassigned'})."
            )
            telemetry_sources.append(f"fields:{field.id}")
            latest_soil = (
                db.query(SoilSample)
                .filter(SoilSample.field_id == field.id, SoilSample.tenant_id == tenant_id)
                .order_by(SoilSample.sampled_at.desc())
                .first()
            )
            if latest_soil:
                telemetry_sources.append(f"soil_samples:{latest_soil.id}")
                context_notes.append(
                    f"Latest soil test: N={latest_soil.nitrogen_n}, P={latest_soil.phosphorus_p}, K={latest_soil.potassium_k}, pH={latest_soil.ph}, moisture={latest_soil.moisture_pct}%, fertility={latest_soil.fertility_class}."
                )
            latest_sat = (
                db.query(SatelliteObservation)
                .filter(SatelliteObservation.field_id == field.id, SatelliteObservation.tenant_id == tenant_id)
                .order_by(SatelliteObservation.captured_at.desc())
                .first()
            )
            if latest_sat:
                telemetry_sources.append(f"satellite:{latest_sat.id}")
                context_notes.append(
                    f"Satellite NDVI={latest_sat.ndvi}, EVI={latest_sat.evi}, canopy={latest_sat.land_cover_class}."
                )
            fs = get_online_features(db, tenant_id, field.id)
            if fs:
                telemetry_sources.append(f"feature_store:v{fs['version']}")

    latest_weather = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.tenant_id == tenant_id)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )
    if latest_weather:
        telemetry_sources.append(f"weather:{latest_weather.id}")
        context_notes.append(
            f"Recent weather ({latest_weather.region}): {latest_weather.temperature_c}C, humidity {latest_weather.humidity_pct}%, rainfall {latest_weather.rainfall_mm}mm, risk={latest_weather.risk_type} ({latest_weather.risk_level})."
        )

    # Role-based access check for market/economic context (e.g., suppliers do not receive private farm margin/price advisory)
    if user_role in {"admin", "farmer", "business", "analyst", "agronomist"} and any(
        k in q_lower for k in ("price", "market", "profit", "harvest", "sell")
    ):
        mkt = (
            db.query(MarketPrice)
            .filter(MarketPrice.tenant_id == tenant_id)
            .order_by(MarketPrice.recorded_at.desc())
            .first()
        )
        if mkt:
            telemetry_sources.append(f"market_prices:{mkt.id}")
            context_notes.append(
                f"Latest market benchmark ({mkt.commodity} @ {mkt.market_hub}): ${mkt.price_per_tonne}/t (demand index {mkt.demand_index})."
            )

    parts = []
    if context_notes:
        parts.append("Farm Context: " + " ".join(context_notes))
    if citations:
        parts.append("Agronomic Guidance: " + " ".join(c["excerpt"] for c in citations[:2]))
    else:
        parts.append(
            "Agronomic Guidance: No direct KB article matched this exact phrasing; keep soil NPK and pH diagnostics updated, schedule ET0-aligned drip irrigation, and scout weekly."
        )

    confidence = round(min(0.96, max(0.35 if citations or context_notes else 0.2, max_sim + (0.25 if context_notes else 0.1))), 3)
    sources = [f"{c['source_name']} ({c['slug']})" for c in citations] + telemetry_sources

    return {
        "question": question,
        "answer": "\n\n".join(parts),
        "citations": citations,
        "sources": sources,
        "confidence": confidence,
        "abstained": False,
        "field_context_used": bool(field_id and context_notes),
        "role_scoped": user_role,
    }

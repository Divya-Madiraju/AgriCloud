"""Idempotent database seed data for roles, permissions, crop catalog, subsidies, and KB."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.db.models import (
    CropCatalog,
    KnowledgeArticle,
    Permission,
    Role,
    RolePermission,
    SubsidyScheme,
)

DEFAULT_ROLES = {
    "admin": "Platform and tenant super administrator",
    "farmer": "Farm owner and agricultural operator",
    "agronomist": "Certified crop and soil advisor",
    "researcher": "Agricultural scientist and trial analyst",
    "supplier": "Input supplier and logistics partner",
    "business": "Agribusiness enterprise executive",
    "gov_official": "Government agriculture and subsidy officer",
    "analyst": "Data and market intelligence analyst",
}

DEFAULT_PERMISSIONS = [
    ("farms:read", "farms", "Read farms and fields"),
    ("farms:write", "farms", "Create and modify farms and fields"),
    ("soil:write", "soil", "Upload and analyze soil samples"),
    ("ml:infer", "ai_ml", "Run AI/ML predictions"),
    ("ml:manage", "mlops", "Train, register, and promote ML models"),
    ("iot:manage", "iot", "Provision devices and ingest telemetry"),
    ("supply:manage", "supply_chain", "Manage inventory and orders"),
    ("finance:read", "finance", "View financial transactions and profitability"),
    ("finance:write", "finance", "Record financial transactions"),
    ("research:manage", "research", "Create and evaluate agronomic experiments"),
    ("admin:manage", "admin", "Manage tenant users, roles, and diagnostics"),
]

ROLE_PERMISSION_MAP = {
    "admin": [p[0] for p in DEFAULT_PERMISSIONS],
    "farmer": ["farms:read", "farms:write", "soil:write", "ml:infer", "iot:manage", "finance:read", "finance:write"],
    "agronomist": ["farms:read", "soil:write", "ml:infer", "research:manage"],
    "researcher": ["farms:read", "ml:infer", "ml:manage", "research:manage"],
    "supplier": ["supply:manage"],
    "business": ["farms:read", "ml:infer", "supply:manage", "finance:read", "finance:write"],
    "gov_official": ["farms:read", "finance:read"],
    "analyst": ["farms:read", "ml:infer", "finance:read"],
}

DEFAULT_CROPS = [
    ("rice", "Oryza sativa", "cereal", 5.5, 7.0, 20.0, 35.0, 1200.0, 120, 4.8, ["South Asia", "Southeast Asia", "East Asia"]),
    ("wheat", "Triticum aestivum", "cereal", 6.0, 7.5, 12.0, 25.0, 500.0, 130, 4.2, ["North America", "Europe", "South Asia"]),
    ("maize", "Zea mays", "cereal", 5.8, 7.2, 18.0, 32.0, 600.0, 110, 6.0, ["Americas", "Africa", "South Asia"]),
    ("soybean", "Glycine max", "legume", 6.0, 6.8, 20.0, 30.0, 520.0, 105, 3.1, ["Americas", "South Asia"]),
    ("cotton", "Gossypium hirsutum", "fiber", 6.0, 7.8, 22.0, 36.0, 750.0, 160, 2.4, ["South Asia", "North America", "Central Asia"]),
    ("chickpea", "Cicer arietinum", "pulse", 6.0, 7.5, 15.0, 28.0, 350.0, 100, 1.9, ["South Asia", "Middle East"]),
    ("coffee", "Coffea arabica", "beverage", 5.0, 6.5, 15.0, 25.0, 1400.0, 240, 1.6, ["South America", "East Africa", "South Asia"]),
    ("tomato", "Solanum lycopersicum", "vegetable", 5.8, 7.0, 18.0, 29.0, 550.0, 85, 28.0, ["Global"]),
    ("potato", "Solanum tuberosum", "tuber", 5.2, 6.5, 12.0, 24.0, 500.0, 95, 24.0, ["Europe", "North America", "South Asia"]),
    ("sugarcane", "Saccharum officinarum", "cash_crop", 6.0, 7.5, 22.0, 38.0, 1600.0, 330, 72.0, ["South Asia", "South America"]),
]

DEFAULT_SUBSIDIES = [
    (
        "SUB-DRIP-2026",
        "Precision Micro-Irrigation & Drip Modernization Grant",
        "global",
        15000.0,
        {"min_area_ha": 0.5, "max_area_ha": 100.0, "requires_soil_test": True},
        "Covers up to 55% capital subsidy for drip/sprinkler precision irrigation and soil moisture telemetry.",
    ),
    (
        "SUB-SOIL-2026",
        "Soil Carbon & Organic Fertility Transition Program",
        "global",
        8500.0,
        {"min_area_ha": 1.0, "organic_preferred": True},
        "Incentive grant supporting soil health diagnostics, bio-fertilizers, and regenerative cover cropping.",
    ),
    (
        "SUB-CLIMATE-2026",
        "Climate-Resilient Crop Insurance Premium Support",
        "global",
        5000.0,
        {"min_area_ha": 0.25},
        "Subsidizes parametric weather-index crop insurance premiums for smallholder and mid-scale farms.",
    ),
]

DEFAULT_KB_ARTICLES = [
    (
        "nitrogen-split-application",
        "Optimizing Split Nitrogen Application for Cereals",
        "fertilizer",
        "en",
        "Applying nitrogen in 3 split doses (basal, active tillering, panicle initiation) reduces leaching by 25-35% and improves grain protein and yield efficiency.",
        ["nitrogen", "fertilizer", "cereals", "rice", "wheat"],
    ),
    (
        "drip-irrigation-et0",
        "Using Penman-Monteith ET0 for Precision Drip Scheduling",
        "irrigation",
        "en",
        "Reference evapotranspiration (ET0) multiplied by crop coefficient (Kc) determines daily crop water demand. Adjusting schedules for effective rainfall avoids root hypoxia.",
        ["irrigation", "et0", "water", "drip"],
    ),
    (
        "integrated-pest-management",
        "Integrated Pest Management (IPM) Thresholds & Biological Controls",
        "pest_disease",
        "en",
        "Deploy pheromone traps and inspect leaves weekly. Apply targeted biopesticides (e.g., Neem oil, Trichoderma, Bacillus thuringiensis) before resorting to synthetic sprays.",
        ["ipm", "pest", "disease", "biocontrol"],
    ),
    (
        "soil-ph-remediation",
        "Managing Acidic and Alkaline Soils with Lime and Gypsum",
        "soil",
        "en",
        "Soil pH below 5.5 limits phosphorus availability and triggers aluminum toxicity; apply agricultural lime based on buffer pH. Alkaline sodic soils (pH > 8.2) respond to gypsum and organic matter.",
        ["soil", "ph", "lime", "gypsum"],
    ),
]


def seed_reference_data(db: Session) -> None:
    """Populate reference roles, permissions, crop catalog, subsidies, and KB articles."""
    existing_perms = {p.code: p for p in db.query(Permission).all()}
    for code, module, desc in DEFAULT_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            existing_perms[code] = perm
    db.flush()

    existing_roles = {r.name: r for r in db.query(Role).all()}
    for rname, desc in DEFAULT_ROLES.items():
        role = existing_roles.get(rname)
        if not role:
            role = Role(name=rname, description=desc, is_system=True)
            db.add(role)
            db.flush()
            existing_roles[rname] = role
        current_perm_ids = {rp.permission_id for rp in role.permissions}
        for pcode in ROLE_PERMISSION_MAP.get(rname, []):
            perm = existing_perms[pcode]
            if perm.id not in current_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    existing_crops = {c.name for c in db.query(CropCatalog).all()}
    for row in DEFAULT_CROPS:
        if row[0] not in existing_crops:
            db.add(
                CropCatalog(
                    name=row[0],
                    scientific_name=row[1],
                    category=row[2],
                    optimal_ph_min=row[3],
                    optimal_ph_max=row[4],
                    optimal_temp_min=row[5],
                    optimal_temp_max=row[6],
                    water_requirement_mm=row[7],
                    growing_days=row[8],
                    base_yield_t_ha=row[9],
                    regions=row[10],
                    notes=f"Standard agronomic envelope for {row[0]}.",
                )
            )

    existing_schemes = {s.code for s in db.query(SubsidyScheme).all()}
    for code, title, region, max_amt, rules, desc in DEFAULT_SUBSIDIES:
        if code not in existing_schemes:
            db.add(
                SubsidyScheme(
                    code=code,
                    title=title,
                    region=region,
                    max_grant_amount=max_amt,
                    eligibility_rules=rules,
                    description=desc,
                )
            )

    existing_kb = {a.slug for a in db.query(KnowledgeArticle).all()}
    for slug, title, cat, lang, content, tags in DEFAULT_KB_ARTICLES:
        if slug not in existing_kb:
            db.add(
                KnowledgeArticle(
                    slug=slug,
                    title=title,
                    category=cat,
                    language=lang,
                    content=content,
                    tags=tags,
                )
            )

    db.commit()

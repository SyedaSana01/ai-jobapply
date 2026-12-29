"""Central registry of all 10 supported job portal adapters."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from app.core.security import decrypt_secret
from app.db.models import PortalConnection
from app.portals.base import BasePortalAdapter, NormalizedJob
from app.portals.remoteok import RemoteOKAdapter
from app.portals.himalayas import HimalayasAdapter
from app.portals.arbeitnow import ArbeitnowAdapter
from app.portals.naukri import NaukriAdapter
from app.portals.linkedin import LinkedInAdapter
from app.portals.indeed import IndeedAdapter
from app.portals.indian_and_global import (
    WellfoundAdapter,
    FounditAdapter,
    InternshalaAdapter,
    GlassdoorAdapter,
)

PORTAL_ADAPTERS: list[BasePortalAdapter] = [
    NaukriAdapter(),
    LinkedInAdapter(),
    IndeedAdapter(),
    HimalayasAdapter(),
    WellfoundAdapter(),
    FounditAdapter(),
    InternshalaAdapter(),
    GlassdoorAdapter(),
    RemoteOKAdapter(),
    ArbeitnowAdapter(),
]

ADAPTER_BY_KEY: dict[str, BasePortalAdapter] = {a.portal_key: a for a in PORTAL_ADAPTERS}


def get_adapter(portal_key: str) -> BasePortalAdapter | None:
    return ADAPTER_BY_KEY.get(portal_key)


def ensure_user_portals(db, user_id: int) -> list[PortalConnection]:
    """Ensure every user has a DB row for all 10 supported job portals."""
    existing = {
        p.portal_key: p
        for p in db.query(PortalConnection).filter(PortalConnection.user_id == user_id).all()
    }
    created = False
    for adapter in PORTAL_ADAPTERS:
        if adapter.portal_key not in existing:
            default_status = "ready_public_api" if adapter.discovery_supported else "assisted_only"
            row = PortalConnection(
                user_id=user_id,
                portal_key=adapter.portal_key,
                portal_name=adapter.portal_name,
                enabled=adapter.discovery_supported,  # Enable live API portals by default
                connection_status=default_status,
                integration_type=adapter.integration_type,
                automation_supported=adapter.automation_supported,
                discovery_supported=adapter.discovery_supported,
                notes=adapter.compliance_note,
            )
            db.add(row)
            existing[adapter.portal_key] = row
            created = True
    if created:
        db.commit()
    return [existing[a.portal_key] for a in PORTAL_ADAPTERS]


async def search_portals_concurrently(
    portal_rows: list[PortalConnection],
    keywords: list[str],
    limit_per_portal: int = 25,
) -> tuple[list[NormalizedJob], dict[str, dict[str, Any]]]:
    """Search multiple enabled portals simultaneously with isolated error handling."""

    async def _run_one(row: PortalConnection) -> tuple[str, list[NormalizedJob], str]:
        adapter = get_adapter(row.portal_key)
        if not adapter:
            return row.portal_key, [], "Unknown portal adapter"
        creds: dict[str, Any] = {}
        if row.encrypted_credentials:
            try:
                creds = json.loads(decrypt_secret(row.encrypted_credentials) or "{}")
            except Exception:
                creds = {}
        try:
            jobs = await adapter.discover(keywords=keywords, limit=limit_per_portal, credentials=creds)
            return row.portal_key, jobs, ""
        except Exception as exc:
            return row.portal_key, [], str(exc)

    results = await asyncio.gather(*[_run_one(r) for r in portal_rows])
    all_jobs: list[NormalizedJob] = []
    report: dict[str, dict[str, Any]] = {}
    for key, jobs, err in results:
        adapter = get_adapter(key)
        all_jobs.extend(jobs)
        report[key] = {
            "portal_name": adapter.portal_name if adapter else key,
            "count": len(jobs),
            "error": err,
            "integration_type": adapter.integration_type if adapter else "unknown",
        }
    return all_jobs, report

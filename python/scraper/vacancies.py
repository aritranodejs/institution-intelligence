"""Vacancy scrape entrypoint — live sources only (no demo/mock data)."""

from __future__ import annotations

import asyncio
from typing import Any

from scraper.live import scrape_vacancies_live


def scrape_vacancies(
    query: str = "",
    institution_types: list[str] | None = None,
    institution_sectors: list[str] | None = None,
    locations: list[str] | None = None,
    extra_sources: list[dict[str, Any]] | None = None,
    **_ignored: Any,
) -> dict:
    return asyncio.run(
        scrape_vacancies_live(
            query=query,
            institution_types=institution_types,
            institution_sectors=institution_sectors,
            locations=locations,
            extra_sources=extra_sources,
        )
    )

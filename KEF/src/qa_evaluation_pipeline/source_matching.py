"""Source URL normalization, canonical aliases, and near-miss helpers."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import unquote, urlparse


def normalize_source_id(source: Any) -> str:
    """Normalize source URLs so scheme, query strings, fragments, and casing do not affect matching."""
    if not source:
        return ""
    value = str(source).strip()
    if not value:
        return ""

    parsed = urlparse(value)
    if parsed.netloc:
        host = parsed.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        path = unquote(parsed.path or "").rstrip("/").lower()
        return _normalize_air_canada_path(f"{host}{path}" or host)

    return _normalize_air_canada_path(re.sub(r"\s+", " ", value).strip().lower())


def _normalize_air_canada_path(source_id: str) -> str:
    """Collapse common Air Canada URL variants before alias matching."""
    if not source_id.startswith("aircanada.com/"):
        return source_id

    value = source_id
    value = value.replace("aircanada.com/content/aircanada/", "aircanada.com/", 1)
    value = value.replace("aircanada.com/home/", "aircanada.com/ca/en/aco/home/", 1)

    vanity_paths = {
        "aircanada.com/aeroplan": "aircanada.com/ca/en/aco/home/aeroplan.html",
        "aircanada.com/aircanada": "aircanada.com/ca/en/aco/home.html",
        "aircanada.com/elitebenefits": "aircanada.com/ca/en/aco/home/aeroplan/status/benefits.html",
        "aircanada.com/forbusiness": "aircanada.com/ca/en/aco/home/book/business-travel/for-business.html",
        "aircanada.com/lounge": "aircanada.com/ca/en/aco/home/fly/premium-services/maple-leaf-lounges.html",
    }
    return vanity_paths.get(value, value)


_CANONICAL_ALIAS_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html",
        (
            "aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html",
            "aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html",
            "aircanada.com/ca/en/aco/home/fly/customer-support/cancel-booking.html",
            "aircanada.com/home/fly/customer-support/cancellation-refund.html",
        ),
    ),
    (
        "aircanada.com/ca/en/aco/home/fly/premium-services/maple-leaf-lounges.html",
        (
            "aircanada.com/ca/en/aco/home/fly/premium-services/maple-leaf-lounges.html",
            "aircanada.com/ca/en/aco/home/fly/premium-services/maple-leaf-lounges/maple-leaf-lounge-details.html",
            "aircanada.com/lounges-termsandconditions",
            "aircanada.com/lounge",
        ),
    ),
)

_REDIRECT_ALIAS_PAIRS: tuple[tuple[str, str], ...] = (
    ("aircanada.com/healthandsafety", "aircanada.com/ca/en/aco/home/plan/travel-requirements/travel-ready-hub.html"),
    ("aircanada.com/flexiblebooking", "aircanada.com/ca/en/aco/home/plan/travel-requirements/travel-ready-hub.html"),
    (
        "aircanada.com/ca/en/aco/home/book/travel-news-and-updates/2020/back-to-school.html",
        "aircanada.com/ca/en/aco/home/plan/travel-requirements/travel-ready-hub.html",
    ),
    ("aircanada.com/aeroplanpartners", "aircanada.com/ca/en/aco/home/aeroplan/partners.html"),
    (
        "aircanada.com/ca/en/aco/home/aeroplan/status/tiers/report.html",
        "aircanada.com/ca/en/aco/home/aeroplan/status/eupgrades/report.html",
    ),
    ("aircanada.com/adhereraeroplan", "aircanada.com/aeroplan/member/enrolment"),
    ("aircanada.com/joinaeroplan", "aircanada.com/aeroplan/member/enrolment"),
    ("aircanada.com/monaeroplan", "aircanada.com/aeroplan/member/dashboard"),
    (
        "aircanada.com/passengerrights",
        "aircanada.com/ca/en/aco/home/fly/flight-information/delayed-flights-and-cancellations/passenger-rights.html",
    ),
    (
        "aircanada.com/refundrequest",
        "aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html",
    ),
    (
        "aircanada.com/aeroplan-inactivitypolicy",
        "aircanada.com/ca/en/aco/home/aeroplan/your-aeroplan/inactivity-policy.html",
    ),
    (
        "aircanada.com/aeroplan-comptesinactifs",
        "aircanada.com/ca/fr/aco/home/aeroplan/your-aeroplan/inactivity-policy.html",
    ),
    (
        "aircanada.com/familytraveltips",
        "aircanada.com/ca/en/aco/home/plan/peace-of-mind/family-travel-tips.html",
    ),
    ("aircanada.com/eupgrades", "aircanada.com/ca/en/aco/home/aeroplan/status/eupgrades.html"),
    (
        "aircanada.com/eupgrade-termsandconditions",
        "aircanada.com/ca/en/aco/home/aeroplan/status/eupgrades/terms-and-conditions.html",
    ),
    ("aircanada.com/depositpoints", "aircanada.com/ca/en/aco/home/aeroplan/your-aeroplan/deposit.html"),
    ("aircanada.com/depotdepoints", "aircanada.com/ca/fr/aco/home/aeroplan/your-aeroplan/deposit.html"),
    (
        "aircanada.com/ca/en/aco/home/plan/peace-of-mind/on-my-way.html",
        "aircanada.com/ca/en/aco/home/plan/peace-of-mind/travel-insurance.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/fly/at-the-airport/airport-information/toronto-pearson-international-airport.html",
        "aircanada.com/ca/en/aco/home/book/why-book-with-us.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/fly/at-the-airport/airport-information/calgary-airport.html",
        "aircanada.com/ca/en/aco/home/book/why-book-with-us.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/book/travel-news-and-updates/2024/eta-for-flights-to-uk.html",
        "aircanada.com/ca/en/aco/home/book/travel-news-and-updates/2026/eta-for-flights-to-uk.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/altitude/program-overview/program-updates.html",
        "aircanada.com/ca/en/aco/home/aeroplan/status/qualification.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/altitude/eupgrades/last-minute-upgrade-purchase.html",
        "aircanada.com/ca/en/aco/home/book/upgrades/last-minute-upgrade-purchase.html",
    ),
    ("aircanada.com/ca/en/aco/home/altitude/aeroplan.html", "aircanada.com/ca/en/aco/home/aeroplan.html"),
    (
        "aircanada.com/ca/en/aco/home/aeroplan/status/tiers/terms-and-conditions.html",
        "aircanada.com/ca/en/aco/home/aeroplan/status/eupgrades/terms-and-conditions.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/aeroplan/status/super-elite.html",
        "aircanada.com/ca/en/aco/home/aeroplan/status/tiers.html",
    ),
    (
        "aircanada.com/ca/en/aco/home/aeroplan/acearn.html",
        "aircanada.com/ca/en/aco/home/aeroplan/earn/air-canada.html",
    ),
    ("aircanada.com/aeroplanestore", "aircanada.com/ca/en/aco/home/aeroplan/estore.html"),
    ("aircanada.com/achomebeta/ca/en/aco/flights", "aircanada.com/home/ca/en/aco/flights"),
    ("aircanada.com/achomebeta/ca/en/aco/flight-status", "aircanada.com/home/ca/en/aco/flight-status"),
    ("aircanada.com/acpoints2026", "aircanada.com/ca/fr/aco/home/aeroplan/earn/air-canada.html"),
    ("aircanada.com/achomebeta/ca/en/aco/checkin", "aircanada.com/home/ca/en/aco/checkin"),
    (
        "aircanada.com/aeroplan-cibcbenefits",
        "aircanada.com/ca/en/aco/home/aeroplan/credit-cards/cibc/benefits.html",
    ),
    ("aircanada.com/accessibility", "aircanada.com/ca/en/aco/home/plan/accessibility.html"),
)


def _build_alias_map() -> dict[str, str]:
    aliases: dict[str, str] = {}
    for canonical, group in _CANONICAL_ALIAS_GROUPS:
        canonical_id = normalize_source_id(canonical)
        for source in group:
            aliases[normalize_source_id(source)] = canonical_id
    for alias, canonical in _REDIRECT_ALIAS_PAIRS:
        aliases[normalize_source_id(alias)] = normalize_source_id(canonical)
    return aliases


_ALIAS_TO_CANONICAL = _build_alias_map()


def canonical_source_id(source: Any) -> str:
    """Return the canonical source id used for source-equivalence scoring."""
    source_id = normalize_source_id(source)
    return _ALIAS_TO_CANONICAL.get(source_id, source_id)


def extract_result_source_ids(result: dict) -> set[str]:
    """Extract normalized source identifiers from a normalized search result."""
    source_values: list[Any] = []
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    for container in (result, metadata):
        for key in (
            "source_url",
            "url",
            "source",
            "uri",
            "href",
            "canonical_url",
            "page_url",
            "document_url",
        ):
            if container.get(key):
                source_values.append(container[key])

    content = str(result.get("content") or "")
    source_line_urls = re.findall(r"(?im)^\s*Source:\s*(https?://[^\s)\],]+)", content)
    if source_line_urls:
        source_values.extend(source_line_urls)
    elif not source_values:
        source_values.extend(re.findall(r"https?://[^\s)\],]+", content))
    return {source_id for value in source_values if (source_id := normalize_source_id(value))}


def canonicalize_source_ids(source_ids: set[str]) -> set[str]:
    """Map normalized source ids to canonical-equivalent ids."""
    return {canonical_source_id(source_id) for source_id in source_ids if source_id}


def is_parent_child_near_miss(expected_source_id: str, retrieved_source_id: str) -> bool:
    """Return true when one URL is a parent/child page of the other after normalization."""
    expected = normalize_source_id(expected_source_id)
    retrieved = normalize_source_id(retrieved_source_id)
    if not expected or not retrieved or expected == retrieved:
        return False
    expected_stem = expected[:-5] if expected.endswith(".html") else expected
    retrieved_stem = retrieved[:-5] if retrieved.endswith(".html") else retrieved
    return retrieved.startswith(f"{expected_stem}/") or expected.startswith(f"{retrieved_stem}/")

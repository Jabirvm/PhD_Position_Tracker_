"""Collector for EURAXESS and MSCA programme pages."""

from urllib.parse import quote_plus
from collectors._common import fetch_soup, extract_generic_job_links


def collect(source: dict, config: dict, logger) -> list:
    url = source["url"]
    name = source["name"]
    source_type = source.get("source_type", "")
    timeout = config["tracking_settings"]["request_timeout_seconds"]
    retries = config["tracking_settings"]["max_retries"]
    backoff = config["tracking_settings"]["retry_backoff_seconds"]

    if source_type in {"programme_overview_page", "general_research_portal", "funding_agency_portal"}:
        logger.info(
            f"[{name}] Treated as overview/programme portal ({url}); "
            "no direct job advertisements fabricated from overview page."
        )
        return []

    target_url = url
    if "euraxess.ec.europa.eu/jobs/search" in url and "keywords=" not in url:
        sep = "&" if "?" in url else "?"
        target_url = f"{url}{sep}keywords={quote_plus('astrophysics')}"

    soup = fetch_soup(target_url, timeout=timeout, max_retries=retries, backoff=backoff)
    records = extract_generic_job_links(soup, target_url, name, config, default_institution="EURAXESS Partner")
    logger.info(f"[{name}] Collected {len(records)} candidate positions.")
    return records

"""Collector for societies, forums, general portals, and remaining sources."""

from collectors._common import fetch_soup, extract_generic_job_links


def collect(source: dict, config: dict, logger) -> list:
    url = source["url"]
    name = source["name"]
    source_type = source.get("source_type", "")
    timeout = config["tracking_settings"]["request_timeout_seconds"]
    retries = config["tracking_settings"]["max_retries"]
    backoff = config["tracking_settings"]["retry_backoff_seconds"]

    if source_type in {"programme_overview_page", "general_research_portal", "funding_agency_portal"}:
        logger.info(f"[{name}] General/programme portal ({url}); skipping synthetic job creation.")
        return []

    soup = fetch_soup(url, timeout=timeout, max_retries=retries, backoff=backoff)
    records = extract_generic_job_links(soup, url, name, config, default_institution=name)
    logger.info(f"[{name}] Collected {len(records)} candidate positions.")
    return records

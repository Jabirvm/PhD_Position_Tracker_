"""Collector for university and institutional portals."""

from collectors._common import fetch_soup, extract_generic_job_links


def collect(source: dict, config: dict, logger) -> list:
    url = source["url"]
    name = source["name"]
    timeout = config["tracking_settings"]["request_timeout_seconds"]
    retries = config["tracking_settings"]["max_retries"]
    backoff = config["tracking_settings"]["retry_backoff_seconds"]

    soup = fetch_soup(url, timeout=timeout, max_retries=retries, backoff=backoff)
    records = extract_generic_job_links(soup, url, name, config, default_institution=name)
    logger.info(f"[{name}] Collected {len(records)} candidate positions.")
    return records

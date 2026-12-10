"""Collector for FindAPhD (Astrophysics & Astronomy)."""

from urllib.parse import urljoin
from collectors._common import fetch_soup, extract_generic_job_links, clean_text, build_record


def collect(source: dict, config: dict, logger) -> list:
    url = source["url"]
    name = source["name"]
    timeout = config["tracking_settings"]["request_timeout_seconds"]
    retries = config["tracking_settings"]["max_retries"]
    backoff = config["tracking_settings"]["retry_backoff_seconds"]

    soup = fetch_soup(url, timeout=timeout, max_retries=retries, backoff=backoff)
    records = []
    seen = set()

    for card in soup.select(".phd-result, .results-card, article, .row"):
        link = card.find("a", href=True)
        if not link:
            continue
        href = urljoin(url, link["href"].strip())
        title = clean_text(link.get_text(" ", strip=True))
        if not title or href in seen or "/phds/" not in href:
            continue
        seen.add(href)

        text = clean_text(card.get_text(" ", strip=True))
        inst_el = card.find(class_=lambda c: c and any(k in c.lower() for k in ["inst", "uni", "school"]))
        inst = clean_text(inst_el.get_text(" ", strip=True)) if inst_el else "Not specified"

        rec = build_record(
            title=f"PhD Position: {title}" if "phd" not in title.lower() else title,
            institution=inst,
            description=text[:450],
            application_url=href,
            source_name=name,
            config=config,
        )
        if rec:
            records.append(rec)

    if not records:
        records = extract_generic_job_links(soup, url, name, config)

    logger.info(f"[{name}] Collected {len(records)} candidate positions.")
    return records

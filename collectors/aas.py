"""Collector for AAS Job Register."""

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

    for row in soup.select("table tr, .job-listing, .views-row, article"):
        link = row.find("a", href=True)
        if not link:
            continue
        title = clean_text(link.get_text(" ", strip=True))
        href = urljoin(url, link["href"].strip())
        if not title or href in seen:
            continue
        seen.add(href)

        row_text = clean_text(row.get_text(" ", strip=True))
        cells = [clean_text(c.get_text(" ", strip=True)) for c in row.find_all(["td", "th"])]
        institution = cells[1] if len(cells) > 1 and cells[1] else "Not specified"
        deadline = cells[2] if len(cells) > 2 and cells[2] else "Not specified"

        rec = build_record(
            title=title,
            institution=institution,
            description=row_text[:450],
            application_url=href,
            source_name=name,
            config=config,
            deadline=deadline,
        )
        if rec:
            records.append(rec)

    if not records:
        records = extract_generic_job_links(soup, url, name, config)

    logger.info(f"[{name}] Collected {len(records)} candidate positions.")
    return records

"""Collector for INSPIRE-HEP Jobs (uses INSPIRE REST API with HTML fallback)."""

from collectors._common import fetch_url, fetch_soup, extract_generic_job_links, build_record, clean_text


def collect(source: dict, config: dict, logger) -> list:
    url = source["url"]
    name = source["name"]
    timeout = config["tracking_settings"]["request_timeout_seconds"]
    retries = config["tracking_settings"]["max_retries"]
    backoff = config["tracking_settings"]["retry_backoff_seconds"]

    records = []
    api_url = "https://inspirehep.net/api/jobs?sort=mostrecent&size=25&page=1&status=open"
    try:
        resp = fetch_url(api_url, timeout=timeout, max_retries=retries, backoff=backoff, accept_json=True)
        payload = resp.json()
        hits = payload.get("hits", {}).get("hits", [])
        for hit in hits:
            md = hit.get("metadata", {})
            recid = md.get("control_number") or hit.get("id", "")
            title = clean_text(md.get("position", ""))
            if not title:
                ranks = md.get("ranks", [])
                title = ranks[0].title() if ranks else ""
            institutions = md.get("institutions", [])
            inst_name = institutions[0].get("value", "Not specified") if institutions else "Not specified"
            desc = clean_text(md.get("description", ""))
            if not desc:
                regions = md.get("regions", [])
                arxiv_cats = md.get("arxiv_categories", [])
                desc = f"{title}. Categories: {', '.join(arxiv_cats)}. Regions: {', '.join(regions)}."
            deadline = md.get("deadline_date") or "Not specified"
            ad_date = md.get("date_created") or "Not specified"
            app_url = f"https://inspirehep.net/jobs/{recid}" if recid else url

            rec = build_record(
                title=title,
                institution=inst_name,
                description=desc[:500],
                application_url=app_url,
                source_name=name,
                config=config,
                deadline=deadline,
                ad_date=ad_date,
                status="Open",
            )
            if rec:
                records.append(rec)
        logger.info(f"[{name}] API returned {len(hits)} hits -> {len(records)} matched positions.")
        return records
    except Exception as exc:
        logger.warning(f"[{name}] API fallback triggered ({exc}); parsing HTML page.")
        soup = fetch_soup(url, timeout=timeout, max_retries=retries, backoff=backoff)
        return extract_generic_job_links(soup, url, name, config, default_institution="INSPIRE-HEP")

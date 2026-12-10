"""Shared HTTP, parsing, role-filtering, categorization, and scoring utilities."""

import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%b %d %Y",
    "%B %d %Y",
    "%m/%d/%Y",
    "%d.%m.%Y",
)

CATEGORY_SIGNALS = {
    "Galactic Dynamics and Galaxy Evolution": [
        "galactic dynamics", "galaxy evolution", "galaxy formation", "barred galaxy",
        "barred galaxies", "bar pattern speed", "corotation", "spiral galaxy",
        "disc galaxy", "disk galaxy", "stellar bar", "quenching", "star formation",
        "morphology", "milky way", "halo structure", "warp", "bulge", "merger",
    ],
    "Cosmological Simulations and Dark Matter": [
        "cosmological simulation", "cosmological simulations", "hydrodynamical",
        "dark matter", "sidm", "cdm", "self-interacting dark matter", "illustristng",
        "tng50", "aida-tng", "gadget", "skirt", "n-body", "halo", "subhalo",
        "dark matter halo", "figure rotation",
    ],
    "Observational Astronomy and Astrophysics": [
        "observational", "observations", "spectroscopy", "photometry", "telescope",
        "survey", "jwst", "hst", "alma", "gaia", "vera rubin", "lsst", "radio astronomy",
        "x-ray", "infrared", "optical", "imaging", "data reduction", "instrument",
    ],
    "Cosmology and Large-Scale Structure": [
        "cosmology", "large-scale structure", "hubble tension", "h0", "supernovae",
        "supernova ia", "quasar", "bao", "baryon acoustic", "cosmic microwave background",
        "cmb", "weak lensing", "galaxy clustering", "redshift", "dark energy", "desi",
    ],
    "Theoretical and Computational Astrophysics": [
        "theoretical astrophysics", "computational astrophysics", "astrophysics",
        "astronomy", "analytical", "numerical", "magnetohydrodynamics", "mhd",
        "gravitational wave", "black hole", "quasinormal", "bayesian", "mcmc",
        "machine learning", "stellar astrophysics", "high-energy astrophysics",
    ],
}

CORE_ASTRO_TERMS = [
    "astrophysics", "astronomy", "cosmology", "galaxy", "galaxies", "galactic",
    "dark matter", "exoplanet", "stellar", "star formation", "quasar", "supernova",
    "observatory", "telescope", "radio astronomy", "gravitational wave", "black hole",
    "high-energy", "space science",
]


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_date_obj(value: str):
    if not value:
        return None
    s = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", str(value).strip(), flags=re.IGNORECASE)
    s = re.sub(r"T.*$", "", s).strip()
    if not s or s.lower() == "not specified":
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def normalize_date_str(value: str, placeholder: str = "Not specified") -> str:
    parsed = parse_date_obj(value)
    if parsed:
        return parsed.strftime("%Y-%m-%d")
    cleaned = clean_text(value) if value else ""
    return cleaned if cleaned else placeholder


def fetch_url(url: str, timeout: int = 25, max_retries: int = 3, backoff: float = 2.0, accept_json: bool = False):
    headers = dict(DEFAULT_HEADERS)
    if accept_json:
        headers["Accept"] = "application/json, text/plain, */*"
    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            return resp
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(backoff * attempt)
    raise RuntimeError(f"Failed fetching {url} after {max_retries} attempts: {last_err}")


def fetch_soup(url: str, timeout: int = 25, max_retries: int = 3, backoff: float = 2.0) -> BeautifulSoup:
    resp = fetch_url(url, timeout=timeout, max_retries=max_retries, backoff=backoff, accept_json=False)
    return BeautifulSoup(resp.text, "html.parser")


def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def is_target_role(title: str, description: str, config: dict) -> bool:
    combined = f"{title} {description}".lower()
    excluded = [k.lower() for k in config.get("excluded_role_keywords", [])]
    title_low = title.lower()
    if any(ex in title_low for ex in excluded):
        allowed_override = [
            "phd", "doctoral", "postdoc", "postdoctoral", "jrf",
            "junior research fellow", "research assistant", "project assistant",
            "research associate", "research scientist",
        ]
        if not any(ov in title_low for ov in allowed_override):
            return False

    targets = [k.lower() for k in config.get("target_role_keywords", [])]
    return any(t in combined for t in targets)


def classify_research_areas(title: str, description: str, categories: list) -> list:
    text = f"{title} {description}".lower()
    matched = []
    for cat in categories:
        signals = CATEGORY_SIGNALS.get(cat, [])
        if any(sig in text for sig in signals):
            matched.append(cat)
    if not matched and any(term in text for term in CORE_ASTRO_TERMS):
        if "Theoretical and Computational Astrophysics" in categories:
            matched.append("Theoretical and Computational Astrophysics")
        elif categories:
            matched.append(categories[0])
    return matched


def compute_relevance_score(title: str, description: str, matched_categories: list) -> int:
    text = f"{title} {description}".lower()
    score = 0
    core_hits = sum(1 for t in CORE_ASTRO_TERMS if t in text)
    if core_hits >= 1:
        score += 35
    if core_hits >= 2:
        score += 15
    if core_hits >= 4:
        score += 10

    cat_hits = sum(1 for sigs in CATEGORY_SIGNALS.values() if any(s in text for s in sigs))
    score += min(cat_hits * 12, 24)

    if any(w in title.lower() for w in ["astrophysics", "astronomy", "cosmology", "galaxy", "dark matter", "phd", "postdoc", "fellow"]):
        score += 10

    if not matched_categories and core_hits == 0:
        return 0

    return max(0, min(100, int(score)))


def build_record(
    title: str,
    institution: str,
    description: str,
    application_url: str,
    source_name: str,
    config: dict,
    funding_salary: str = None,
    deadline: str = None,
    ad_date: str = None,
    start_date: str = None,
    status: str = "Open",
):
    placeholder = config.get("missing_value_placeholder", "Not specified")
    categories = config.get("research_categories", [])

    title_c = clean_text(title)
    inst_c = clean_text(institution) or placeholder
    desc_c = clean_text(description)
    url_c = clean_text(application_url)

    if not title_c or not url_c:
        return None
    if not is_target_role(title_c, desc_c, config):
        return None

    matched_cats = classify_research_areas(title_c, desc_c, categories)
    score = compute_relevance_score(title_c, desc_c, matched_cats)
    if score < 25:
        return None

    def norm_opt(val):
        v = clean_text(val) if val else ""
        return v if v else placeholder

    area_str = "; ".join(matched_cats) if matched_cats else placeholder

    return {
        "Position_Title": title_c,
        "Institution": inst_c,
        "Research_Area": area_str,
        "Research_Description": desc_c if desc_c else title_c,
        "Funding_Status/Salary": norm_opt(funding_salary),
        "Application_Deadline": normalize_date_str(deadline, placeholder),
        "Advertisement_Date": normalize_date_str(ad_date, placeholder),
        "Starting_Date": normalize_date_str(start_date, placeholder),
        "Application_URL": url_c,
        "Source_Website": source_name,
        "Date_First_Detected": today_str(),
        "Position_Status": status if status in config.get("position_status_options", ["Open"]) else "Open",
        "Relevance_Score": str(score),
    }


def extract_generic_job_links(soup: BeautifulSoup, base_url: str, source_name: str, config: dict, default_institution: str = None, limit: int = 40):
    records = []
    seen_urls = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith("#") or href.startswith("mailto:") or href.startswith("javascript:"):
            continue
        full_url = urljoin(base_url, href)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        link_text = clean_text(a.get_text(" ", strip=True))
        if len(link_text) < 8 or len(link_text) > 220:
            continue

        parent = a.find_parent(["li", "article", "tr", "div", "section"])
        context_text = clean_text(parent.get_text(" ", strip=True))[:450] if parent else link_text

        rec = build_record(
            title=link_text,
            institution=default_institution or urlparse(base_url).netloc,
            description=context_text,
            application_url=full_url,
            source_name=source_name,
            config=config,
        )
        if rec:
            records.append(rec)
            if len(records) >= limit:
                break
    return records

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")
STATE_FILE = Path(os.getenv("STATE_FILE", "seen_jobs.json"))
REQUEST_DELAY_SECONDS = float(os.getenv("REQUEST_DELAY_SECONDS", "1.5"))
MAX_PER_SOURCE = int(os.getenv("MAX_PER_SOURCE", "25"))
TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "15"))

SEARCH_TERMS = [
    "cloud engineer",
    "devops engineer",
    "platform engineer",
    "site reliability engineer",
]

POSITIVE_SIGNALS = [
    "opt",
    "f-1",
    "international student",
    "international students",
    "employment authorization",
    "work authorization",
    "visa sponsorship",
    "sponsorship available",
    "will sponsor",
    "willing to sponsor",
]

NEGATIVE_SIGNALS = [
    "no sponsorship",
    "not eligible for sponsorship",
    "unable to sponsor",
    "cannot sponsor",
    "will not sponsor",
    "without sponsorship",
    "without current or future sponsorship",
    "must be authorized to work in the us without sponsorship",
    "us citizen only",
    "must be a us citizen",
    "citizenship required",
    "green card only",
    "security clearance required",
    "top secret clearance",
    "secret clearance",
    "c2c",
    "corp to corp",
    "third party",
    "only us candidates",
]

KEYWORDS = [
    "cloud",
    "devops",
    "platform",
    "site reliability",
    "sre",
    "infrastructure",
    "kubernetes",
    "azure",
    "aws",
    "terraform",
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
]


@dataclass
class Job:
    source: str
    title: str
    company: str
    location: str
    url: str
    snippet: str = ""
    posted: str = ""
    work_auth_signal: str = "unknown"
    score: int = 0

    @property
    def uid(self) -> str:
        return f"{self.source}|{self.url or self.title}|{self.company}|{self.location}"


class JobScraper:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENTS[0],
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            }
        )

    def get(self, url: str, *, referer: Optional[str] = None) -> requests.Response:
        headers = {}
        if referer:
            headers["Referer"] = referer
        try:
            response = self.session.get(url, headers=headers, timeout=TIMEOUT)
            response.raise_for_status()
            time.sleep(REQUEST_DELAY_SECONDS)
            return response
        except requests.RequestException as exc:
            raise RuntimeError(f"Request failed for {url}: {exc}") from exc


def require_env() -> None:
    if not DISCORD_WEBHOOK_URL:
        raise RuntimeError("Missing DISCORD_WEBHOOK_URL environment variable")


def load_seen() -> Set[str]:
    if not STATE_FILE.exists():
        return set()
    try:
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_seen(seen: Set[str]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def normalize(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_lower(text: str) -> str:
    return normalize(text).lower()


def classify_auth(text: str) -> str:
    blob = normalize_lower(text)
    if any(term in blob for term in NEGATIVE_SIGNALS):
        return "likely_not_opt_friendly"
    if any(term in blob for term in POSITIVE_SIGNALS):
        return "possible_opt_friendly"
    return "unknown"


def is_recent_posting(posted: str) -> bool:
    posted_lower = normalize_lower(posted)
    recent_markers = [
        "today",
        "just posted",
        "just now",
        "1 day",
        "1d ago",
        "24 hours",
        "24 hrs",
        "new",
    ]
    return any(marker in posted_lower for marker in recent_markers)


def score_job(job: Job) -> int:
    blob = normalize_lower(" ".join([job.title, job.company, job.location, job.snippet]))
    score = 0

    for kw in KEYWORDS:
        if kw in blob:
            score += 4

    if "remote" in blob:
        score += 3
    if "united states" in blob or "usa" in blob:
        score += 1

    auth = classify_auth(blob)
    if auth == "possible_opt_friendly":
        score += 5
    elif auth == "likely_not_opt_friendly":
        score -= 20

    posted_lower = normalize_lower(job.posted)
    if any(x in posted_lower for x in ["today", "just now", "1 day", "24 hours", "new"]):
        score += 5
    elif any(x in posted_lower for x in ["2 days", "3 days", "this week"]):
        score += 2

    return score


def linkedin_search_urls(term: str) -> List[str]:
    encoded = quote_plus(term)
    return [
        f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={encoded}&location=United%20States&start=0",
        f"https://www.linkedin.com/jobs/search?keywords={encoded}&location=United%20States",
    ]


def scrape_linkedin(scraper: JobScraper, term: str) -> List[Job]:
    jobs: List[Job] = []
    urls = linkedin_search_urls(term)

    for url in urls:
        try:
            resp = scraper.get(url, referer="https://www.linkedin.com/jobs/")
            soup = BeautifulSoup(resp.text, "html.parser")

            cards = soup.select("li") or soup.select("div.base-card")
            for card in cards:
                title_el = card.select_one("h3") or card.select_one("a.base-card__full-link")
                company_el = card.select_one("h4") or card.select_one("a.hidden-nested-link")
                location_el = card.select_one("span.job-search-card__location") or card.select_one("span")
                link_el = card.select_one("a.base-card__full-link") or card.select_one("a")
                posted_el = card.select_one("time")

                title = normalize(title_el.get_text(" ", strip=True) if title_el else "")
                company = normalize(company_el.get_text(" ", strip=True) if company_el else "")
                location = normalize(location_el.get_text(" ", strip=True) if location_el else "")
                url_value = link_el.get("href", "") if link_el else ""
                posted = normalize(posted_el.get_text(" ", strip=True) if posted_el else "")

                if not title or not url_value:
                    continue

                jobs.append(
                    Job(
                        source="LinkedIn",
                        title=title,
                        company=company or "Unknown company",
                        location=location or "Unknown location",
                        url=url_value,
                        posted=posted,
                    )
                )

                if len(jobs) >= MAX_PER_SOURCE:
                    return jobs

        except Exception as exc:
            print(f"LinkedIn scrape warning for '{term}': {exc}")

    return jobs


def dice_search_url(term: str) -> str:
    return f"https://www.dice.com/jobs?q={quote_plus(term)}&location=United%20States"


def scrape_dice(scraper: JobScraper, term: str) -> List[Job]:
    jobs: List[Job] = []
    url = dice_search_url(term)

    try:
        resp = scraper.get(url, referer="https://www.dice.com/")
        soup = BeautifulSoup(resp.text, "html.parser")

        links = soup.select("a.card-title-link") or soup.select("a[href*='/jobs/detail/']") or soup.select("a")
        for link in links:
            href = link.get("href", "")
            title = normalize(link.get_text(" ", strip=True))

            if not href or not title or "/jobs/detail/" not in href:
                continue

            parent = link.parent
            container_text = normalize(parent.get_text(" ", strip=True) if parent else "")

            company_match = re.search(r"([A-Z][A-Za-z0-9&.,'\- ]{2,})", container_text)
            company = company_match.group(1).strip() if company_match else "Unknown company"

            location_match = re.search(r"([A-Za-z .'-]+,\s*[A-Z]{2}|Remote|United States)", container_text)
            location = location_match.group(1).strip() if location_match else "Unknown location"

            posted_match = re.search(r"(Today|\d+\s*d ago|\d+\s*days ago|Just posted|New|24 hours ago|1 day ago)", container_text, re.I)
            posted = posted_match.group(1) if posted_match else ""

            jobs.append(
                Job(
                    source="Dice",
                    title=title,
                    company=company,
                    location=location,
                    url=href,
                    snippet=container_text[:280],
                    posted=posted,
                )
            )

            if len(jobs) >= MAX_PER_SOURCE:
                break

    except Exception as exc:
        print(f"Dice scrape warning for '{term}': {exc}")

    return jobs


def enrich_job_detail(scraper: JobScraper, job: Job) -> Job:
    try:
        resp = scraper.get(job.url, referer=job.url)
        soup = BeautifulSoup(resp.text, "html.parser")
        text = normalize(soup.get_text(" ", strip=True))
        if text:
            job.snippet = text[:500]
            job.work_auth_signal = classify_auth(text)
        else:
            job.work_auth_signal = classify_auth(job.snippet)
    except Exception:
        job.work_auth_signal = classify_auth(job.snippet)

    job.score = score_job(job)
    return job


def dedupe_jobs(jobs: List[Job]) -> List[Job]:
    seen: Dict[str, Job] = {}
    for job in jobs:
        key = normalize_lower(f"{job.title}|{job.company}|{job.location}")
        current = seen.get(key)
        if current is None or len(job.url) > len(current.url):
            seen[key] = job
    return list(seen.values())


def filter_jobs(jobs: List[Job], seen_ids: Set[str]) -> List[Job]:
    out: List[Job] = []

    for job in jobs:
        if job.uid in seen_ids:
            continue

        blob = normalize_lower(" ".join([job.title, job.company, job.location, job.snippet, job.posted]))

        if not any(k in blob for k in KEYWORDS):
            continue

        if classify_auth(blob) == "likely_not_opt_friendly":
            continue

        if not is_recent_posting(job.posted):
            continue

        out.append(job)

    out.sort(key=lambda j: j.score, reverse=True)
    return out[:20]


def post_to_discord(jobs: List[Job]) -> None:
    if not jobs:
        payload = {
            "content": "No new LinkedIn / Dice cloud, DevOps, platform, or SRE jobs from the last 1 day passed the current filters today."
        }
        resp = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=TIMEOUT)
        resp.raise_for_status()
        return

    intro = {
        "content": (
            f"Found {len(jobs)} new LinkedIn / Dice jobs posted within the last 1 day. "
            "These are scraped from public pages and filtered with authorization heuristics only, so verify each posting manually before applying."
        )
    }
    resp = requests.post(DISCORD_WEBHOOK_URL, json=intro, timeout=TIMEOUT)
    resp.raise_for_status()

    for chunk_start in range(0, len(jobs), 4):
        chunk = jobs[chunk_start:chunk_start + 4]
        embeds = []

        for job in chunk:
            auth_label = {
                "possible_opt_friendly": "Possible OPT-friendly",
                "unknown": "Authorization unclear",
                "likely_not_opt_friendly": "Likely not OPT-friendly",
            }.get(job.work_auth_signal, "Authorization unclear")

            embeds.append(
                {
                    "title": job.title[:250],
                    "url": job.url,
                    "description": (job.snippet[:300] + "...") if len(job.snippet) > 300 else (job.snippet or "No summary available."),
                    "fields": [
                        {"name": "Source", "value": job.source, "inline": True},
                        {"name": "Company", "value": job.company[:100], "inline": True},
                        {"name": "Location", "value": job.location[:100], "inline": True},
                        {"name": "Posted", "value": job.posted or "Unknown", "inline": True},
                        {"name": "OPT signal", "value": auth_label, "inline": True},
                        {"name": "Score", "value": str(job.score), "inline": True},
                    ],
                }
            )

        resp = requests.post(DISCORD_WEBHOOK_URL, json={"embeds": embeds}, timeout=TIMEOUT)
        resp.raise_for_status()


def main() -> None:
    require_env()
    scraper = JobScraper()
    seen_ids = load_seen()
    all_jobs: List[Job] = []

    for term in SEARCH_TERMS:
        print(f"Searching LinkedIn for: {term}")
        linkedin_jobs = scrape_linkedin(scraper, term)
        print(f"LinkedIn returned {len(linkedin_jobs)} jobs for '{term}'")
        all_jobs.extend(linkedin_jobs)

        print(f"Searching Dice for: {term}")
        dice_jobs = scrape_dice(scraper, term)
        print(f"Dice returned {len(dice_jobs)} jobs for '{term}'")
        all_jobs.extend(dice_jobs)

    unique_jobs = dedupe_jobs(all_jobs)
    print(f"Collected {len(all_jobs)} raw jobs, {len(unique_jobs)} unique jobs before enrichment.")

    enriched: List[Job] = []
    for job in unique_jobs[:30]:
        enriched.append(enrich_job_detail(scraper, job))

    final_jobs = filter_jobs(enriched, seen_ids)
    post_to_discord(final_jobs)

    for job in final_jobs:
        seen_ids.add(job.uid)
    save_seen(seen_ids)

    print(f"Posted {len(final_jobs)} jobs to Discord.")


if __name__ == "__main__":
    main()
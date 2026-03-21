# Job Alert — Cloud & DevOps Job Automation

An automated job discovery system that continuously monitors public job boards for **Cloud, DevOps, Platform, and SRE roles in the United States**, filters them based on relevance and work-authorization signals, and delivers curated alerts to Discord in near real-time.

---

## 🚀 Overview

This project transforms manual job searching into an automated pipeline:

**Scrape → Filter → Rank → Notify**

It is designed to help candidates discover newly posted roles early and apply quickly — improving visibility in competitive hiring pipelines.

---

## ✨ Key Features

- 🔍 **Automated Job Discovery**
  - Scrapes publicly available listings from job platforms (LinkedIn, Dice)
  - Targets Cloud / DevOps / Platform / SRE roles

- ⚡ **Freshness Filtering**
  - Only includes jobs posted within the last **24 hours**

- 🎯 **Relevance Scoring**
  - Ranks jobs based on:
    - keywords (Cloud, Kubernetes, Terraform, Azure, AWS)
    - remote/U.S. relevance
    - posting recency

- 🛂 **Work Authorization Heuristics**
  - Filters out roles with signals such as:
    - "no sponsorship"
    - "US citizen only"
    - "security clearance required"
  - Flags potentially OPT-friendly roles

- 🔁 **Deduplication Engine**
  - Prevents duplicate job alerts using persistent state tracking

- 💬 **Discord Integration**
  - Sends structured job alerts via webhook
  - Includes job metadata and direct application links

- ⏱ **Scheduled Automation**
  - Designed to run periodically (e.g., every 3 hours via Task Scheduler)

---

## 🧠 Architecture


Job Sources (LinkedIn, Dice)

↓

Web Scraper

↓

Deduplication Layer

↓

Job Enrichment (details page)

↓

Filtering + Scoring Engine

↓

Top-N Selection

↓

Discord Notification

↓

Persistent State (seen_jobs.json)


---

## 🛠 Tech Stack

- **Python**
- `requests` — HTTP requests
- `beautifulsoup4` — HTML parsing
- Discord Webhooks — Notifications
- Windows Task Scheduler — Automation

---

## 📦 Project Structure


job_alert/

├── job_alert.py # Main scraper + filtering pipeline

├── alert.bat # Batch runner for scheduled execution

├── seen_jobs.json # Deduplication state store

└── README.md


---

## ⚙️ Setup

### 1. Install dependencies

```bash
pip install requests beautifulsoup4
2. Configure environment

Set your Discord webhook:

$env:DISCORD_WEBHOOK_URL="YOUR_WEBHOOK_URL"
▶️ Run Locally
python job_alert.py
⏰ Scheduling (Recommended)

Use Windows Task Scheduler:

Start: 08:00 AM
Repeat: every 3 hours
Duration: 12 hours

This runs at:

08:00 AM
11:00 AM
02:00 PM
05:00 PM
08:00 PM
📊 Filtering Logic

Jobs are included only if they:

Match target domains (Cloud / DevOps / SRE / Platform)
Contain relevant keywords (e.g., AWS, Azure, Kubernetes, Terraform)
Are posted within 1 day
Do not contain strong negative work-authorization signals
⚠️ Limitations
Job scraping depends on public HTML structure (subject to change)
Work-authorization detection is heuristic (not guaranteed)
Some valid jobs may be excluded if posting metadata is incomplete
Some job platforms may rate-limit or block requests
🔮 Future Improvements
CSV / database logging of jobs
Resume matching / ranking
GitHub Actions (cloud-based scheduling)
Multi-channel notifications (email / Slack / WhatsApp)
Company-level filtering and prioritization
ML-based job relevance scoring
📄 License

This project is licensed under the MIT License — see the LICENSE file for details.

👤 Author

Samir Sanyal
Cloud / DevOps Engineer
Indiana University Bloomington
# StoreNazar Pro — functional starter

A runnable FastAPI + SQLite starter for real URL intake, homepage inspection, public contact extraction, explainable heuristic scoring, CRM notes/status, and CSV export.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000 and API docs at http://127.0.0.1:8000/docs.

## Implemented
- Persistent SQLite records; unique URL constraint and duplicate prevention
- User-submitted public website inspection (homepage only)
- Basic Shopify/WooCommerce/WordPress/Hostinger detection
- Public email, `tel:` and WhatsApp-link extraction from fetched homepage
- Contact page and social links from homepage anchors
- Heuristic opportunity score with reasons (not an AI audit)
- Country/platform/opportunity search filters
- Save lead, CRM status, private notes, CSV export
- Pakistan Standard Time timestamps

## Not implemented / not represented as complete
- No global autonomous domain discovery source is connected. The application does not invent stores. The current intake is user-submitted URLs.
- No verified launch-date source, country geolocation, deep crawl, page-speed/mobile audit, AI model, WhatsApp number normalization, or contact-source provenance per field.
- No authentication or multi-user isolation yet; do not expose this starter publicly with private CRM notes.
- No production scheduler/worker. The included scheduled discovery requirement needs a lawful data provider and a persistent server/worker. A phone-based schedule is not a substitute.
- No hosted URL or APK is generated. Android packaging requires Android SDK/build tooling, signing configuration, and a deployment account. None is available in this execution environment.
- No production security review, backups, monitoring, or rate-limit layer.

## Data and safety
Only inspect sites where you have a lawful basis and comply with each site's terms, robots policy, rate limits, and applicable privacy laws. The scanner makes a single homepage request per submitted URL and uses a descriptive user agent. It does not send messages.

## Production next steps
1. Select and approve a legitimate discovery provider (e.g. a permitted domain-intelligence API or authorized directory/feed); review its license, quotas and country coverage.
2. Add per-field evidence URLs, crawl timestamps, provenance, retries, and a durable job queue.
3. Add authentication, authorization, rate limiting, SSRF protections, encrypted secrets, backups and audit logs before public deployment.
4. Add a mobile app/PWA and then build/sign an APK in an Android build environment.

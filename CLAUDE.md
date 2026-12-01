# Gig263 — Live events in Zimbabwe

> Working name. The real name is still to be decided, so the brand lives in one place (`settings.SITE_NAME` plus one logo template, `templates/partials/logo.html`). Renaming is a one-line change.

## What we're building

A mobile-first web app for finding live events in Zimbabwe: gigs, club nights, festivals, comedy, braais, family days and arts. The first target is the **December festive season**. People going out should be able to answer "what's on tonight / this weekend near me?" in seconds, then share an event to WhatsApp.

Related to **Closr**, Trai's wider "find what's nearby" platform. Keep a clean `events` app with a stable API, not coupled to any one UI, so its data can feed Closr later.

**Owner:** Trai (Otenda Innovation and Consultancy), sole developer.

---

## Working rules for Claude Code (read first)

1. **Propose, then wait.** Before any decision or change (new dependency, schema change, file restructure, design direction, deleting anything), describe the plan and why. Don't start until Trai approves it.
2. **Check the schema before writing database code.** Inspect the real tables first (`python manage.py sqlmigrate`, `inspectdb`, `\d table` on Postgres, `DESCRIBE` on MySQL).
3. **Trai is on Windows.** Commands in docs and scripts must work in PowerShell, or include a PowerShell equivalent. Code handed over outside git goes as a **zip** (git bundles have not worked).
4. Keep changes small and reviewable. One concern per commit.

---

## Decisions log

| Date | Decision |
|---|---|
| 2026-11-30 | Repo: github.com/TinoTheo/gig263 |
| 2026-11-30 | Budget **$0**, no card on file. Code stays **host-neutral**: all config from env vars (`DATABASE_URL`, `ALLOWED_HOSTS`, …). No Cloud Run / Cloud SQL / GCS assumptions in code. |
| 2026-11-30 | Hosting target for December: **PythonAnywhere free** (always on, no card). Its free plan blocks outbound non-HTTP connections, so the DB there is its own MySQL; an external Postgres (e.g. Supabase) needs a different host. Code must run on **MySQL and Postgres** — no DB-specific features. Dev default is SQLite. |
| 2026-11-30 | Stack: Django 5.2 LTS, server-rendered templates + HTMX (vendored, no CDN), plain CSS with design tokens (no Tailwind). Anonymous organiser submissions with private WhatsApp number; admin approval is the gate. |
| 2026-11-30 | Data model changes approved: `city` denormalised onto Event (set from venue on save); `price_min_usd` nullable (null = "Price TBC", 0 = "Free"); slug = title + date; "Tonight" = now → 06:00 next morning Harare time, plus events in progress; `approved_by` → User; organisers matched by WhatsApp number. |
| 2026-11-30 | Design reference captured from dzokafest.com into `design/reference/`. Spec in `design/SPEC.md`. |
| 2026-11-30 | **Confirmed: PythonAnywhere free + its MySQL 8** for December (see 2026-12-01: MySQL only on pre-2026 free accounts). Avoid queries that make MySQL convert time zones (`__date`, `__hour`, `TruncDate`, admin `date_hierarchy`): they need time-zone tables the host may not load. Compute day boundaries in Python (see `events/timewindows.py`). The test suite runs on SQLite, Postgres and MySQL. |
| 2026-12-01 | PythonAnywhere changed its free plan in January 2026: **new free accounts get no MySQL** (SQLite only), and unused web apps expire after 1 month (extend monthly). An account created before 15 Jan 2026 keeps MySQL. Deploy guide: `docs/DEPLOY-PYTHONANYWHERE.md` covers both. Live site uses `seed_events --no-samples`. |
| 2026-12-01 | Trai has no PythonAnywhere account yet, so the live site uses **SQLite** (Option B). SQLite runs with a 20s busy timeout and IMMEDIATE transactions; no WAL. Posters are shrunk on upload to ≤1600px JPEG with EXIF removed. |
| 2026-11-30 | Spec and mock-up (`design/mockup.html`) **approved**. Colour palette to be revisited later, so keep every colour in tokens. Navigation: Instagram-style bottom tab bar, icons only (Home · Search · List your event · Tonight · Cities). Adds a `/c/` cities index page. |

---

## MVP scope (approved)

1. **Browse by time:** Tonight · This weekend · Next 7 days · Festive season (1 Dec – 31 Jan) · New Year's Eve. "Today" is the date in Africa/Harare.
2. **Filters:** city (data-driven) and category (Music, Club nights, Festivals, Comedy, Food & braai, Family, Arts). Text search across title, venue, area and city.
3. **Event page:** title, poster, date/time, venue + area + city, price (US$, "Free" when 0), description, organiser. Actions: Share on WhatsApp (`https://wa.me/?text=…`), Directions (Google Maps search URL; lat/lng when venues have it), Add to calendar (`.ics` + Google Calendar link), Get tickets (external link if given). Open Graph tags on every event page.
4. **Organisers submit events:** public form → `pending` → visible only after admin approval. Organiser WhatsApp number collected, never shown publicly.

Out of scope for v1: ticket sales/payments, attendee accounts, reviews, native apps.

## Pages

| Route | Purpose |
|---|---|
| `/` | Feed: time tabs, city and category filters, search. Featured at top |
| `/e/<slug>/` | Event page |
| `/c/` | Cities index (tab bar) |
| `/c/<city>/` | City feed |
| `/submit/` | Organiser submission form |
| `/submit/thanks/` | Confirmation |
| `/admin/` | Approval queue: pending first, approve/reject actions |
| `/api/events/` | Read-only JSON (approved, upcoming) for Closr |

## Design principles

See `design/SPEC.md` (approved). In short: dark-first and image-led; restraint, with no gradient blobs, pill-chip overload, emoji or generic SaaS cards; strong type for titles and dates; mobile first on patchy data (light pages, lazy images, first screen with no JS); allow pinch-zoom, 44px tap targets, visible focus. The first prototype (white page, red hero band, rounded chips, yellow ticket-stub dates) was rejected as cliché. Don't repeat it.

## Definition of done for v1

- [ ] An organiser can submit an event from a phone in under 2 minutes
- [ ] Admin approves it, and it appears in the correct time tab, city and category
- [ ] WhatsApp share shows poster, title and date in the preview
- [ ] Lighthouse mobile performance ≥ 90 on the feed
- [ ] Deployed and reachable over HTTPS (custom domain deferred until there is budget)
- [ ] README covers local setup in PowerShell

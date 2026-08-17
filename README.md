# Neeva360 — Smart Life Assistant

An offline-first, bilingual life-assistant app built around one
profile per user: Money Tracker, Study Help (AI doubt-solving),
Mental Health, Jobs, Health (AI symptom check + hospital referral),
Housing, Backup, a Labour marketplace, Land & House listings, and
Counselling — one login, one local database, one gamified activity
level, syncing to the cloud whenever a connection is available.

Relationships, Business Listings, and Social Reporting have been
removed from this build.

## Project structure

```
neeva360/
├── main.py                     # App entry point, screen manager, connectivity poller
├── neeva360.kv                 # All screen layouts (Kivy language)
├── requirements.txt
├── buildozer.spec              # Android packaging config
├── services/
│   ├── database.py             # SQLite schema + CRUD for every module
│   ├── location_service.py     # GPS with offline/cached fallback, distance sorting
│   ├── sync_service.py         # Connectivity check, pull listings, push queued writes
│   ├── notification_service.py # In-app notifications + labour/property/counselling/health matching
│   ├── ai_service.py           # AI doubt-solving, money insights, symptom check, triage
│   └── profile_service.py      # Cross-module activity summary + gamified level
├── screens/
│   ├── home_screen.py          # Dashboard: profile card, growth ring, status, module grid
│   ├── profile_screen.py       # Photo, name, occupation, bio, activity summary, level
│   ├── money_screen.py         # Money Tracker (local writes; AI insight button)
│   ├── study_screen.py         # Study Help notes (fully local)
│   ├── mental_health_screen.py # Mood log (fully local, private)
│   ├── jobs_screen.py          # Jobs — cached listings, sorted by location
│   ├── health_screen.py        # Vitals log + AI symptom check → hospital match → send report
│   ├── housing_screen.py       # Housing — cached listings, sorted by location
│   ├── backup_screen.py        # Local backup always; cloud backup when online
│   ├── labour_screen.py        # Labour marketplace — post work or post a need
│   ├── property_screen.py      # Land/House sell/rent — measurements, matched buyer alerts
│   ├── doubt_screen.py         # AI study doubt-solving + tutor recommendation
│   ├── counselling_screen.py   # Request support, notifies counsellors, accept flow
│   └── notifications_screen.py # Central inbox for every notification
└── data/                       # SQLite database + local backups live here (created at first run)
```

## How online vs. offline actually works

- **Every write goes to SQLite first**, regardless of connection state.
  Nothing waits on the network to save.
- `services/sync_service.is_online()` does a fast connectivity probe
  (a socket connect to a public DNS resolver, not a full HTTP call) so
  checking status never blocks the UI.
- Writes that also need to reach the server (job applications, social
  reports) are additionally added to a `sync_queue` table at the same
  time they're saved locally.
- `main.py` runs a background thread that polls connectivity every 15
  seconds. The instant it sees offline → online, it calls
  `sync_service.full_sync()`, which:
  1. **Pushes** everything waiting in `sync_queue` to the server.
  2. **Pulls** fresh Jobs / Housing / Hospitals listings and caches
     them locally (`_upsert_cached`, which updates by `remote_id`
     rather than replacing rows — so a locally shortlisted housing
     listing keeps its shortlisted flag after a refresh).
- The Home screen also has a manual **Sync now** button that does the
  same thing on demand.
- Set `API_BASE_URL` in `services/sync_service.py` to your real backend
  before shipping — it currently points at a placeholder.

## How location works

- `services/location_service.py` wraps `plyer.gps`. On a phone with
  location permission granted, `get_current_location()` returns a live
  GPS fix and caches it on the user's row.
- With GPS unavailable — no permission, desktop testing, or no fix
  yet — it falls back to the **last known cached location** instead of
  failing, so Jobs, Housing, Labour, Property, and Health's hospital
  match keep working.
- `haversine_km()` / `sort_by_distance()` sort any cached listing list
  by distance from the current position, entirely offline (no maps API
  call needed just to order results).
- `reverse_geocode()` only calls out to a geocoding API when online;
  offline it just shows raw coordinates so location-tagged actions
  never block on a network call.

## Running locally (desktop, for development)

```bash
python3 -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt
python3 main.py
```

On desktop, GPS will not be available (`plyer` raises
`NotImplementedError`), which is expected — the app falls back to
"Location unavailable" until run on a device, or you can seed
`data/neeva360.db`'s `users.home_lat` / `home_lng` manually for testing.

## Building for Android

```bash
pip install buildozer
buildozer -v android debug
```

This uses `buildozer.spec`, which already requests
`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, and `INTERNET`
permissions.

## Database

SQLite file lives at `data/neeva360.db`, created automatically on
first run by `services/database.init_db()`. Tables: `users`,
`expenses`, `study_items`, `mood_logs`, `jobs`, `job_applications`,
`health_records`, `health_checks`, `hospitals`, `housing_listings`,
`backups`, `sync_queue`, `worker_profiles`, `labour_requests`,
`property_listings`, `property_watches`, `doubt_queries`, `tutors`,
`counselling_requests`, `notifications`, `money_insights` — one
`users` row per person, with every other table keyed to it so a
single profile ties all activity together.

## Profile and the gamified level

`services/profile_service.py` is what makes the app feel like one
connected experience rather than a bundle of separate tools:

- `get_profile()` / `update_profile()` read and write the person's
  name, occupation, bio, and photo path — all columns on `users`.
- `get_activity_summary()` counts this user's rows across every
  module table (money entries, study notes, mood logs, jobs applied
  to, health checks, worker/labour posts, property listings, doubts
  asked, counselling requests).
- `compute_level()` turns that into a points total and a label
  ("Getting started" → "Active member" → "Trusted neighbour" →
  "Community pillar" → "Neeva360 champion"), plus a 0–1 progress
  value toward the next level.
- The Home screen shows this as a photo, level label, and progress
  bar in the header card; the Profile screen shows the full
  breakdown per module and lets the person update their photo (via
  `plyer`'s file chooser, copied into `data/profile_photos/`) and
  details.

## Health: AI symptom check + hospital referral

`health_screen.py` now has two parts: a plain vitals/medication log
(unchanged), and an AI symptom checker:

1. A description of symptoms is saved to `health_checks` immediately.
2. `ai_service.analyze_symptoms()` asks Claude for a plain-language
   assessment and an urgency level (`routine` / `soon` / `urgent`)
   when online; offline, a small keyword list (chest pain, can't
   breathe, severe bleeding, etc.) flags obvious red flags as urgent
   without waiting for a connection — this is a safety net, never a
   diagnosis.
3. `notification_service.find_nearby_hospital()` matches the closest
   hospital from the local `hospitals` cache.
4. Tapping "Send report" queues the report (`send_health_report()`)
   and pushes it immediately if online, or the next time the device
   reconnects — the person is notified either way so they know
   whether it went out now or is waiting.

## Connecting to a real backend

`sync_service.py` expects a REST API with:

- `GET /jobs?lat=..&lng=..`, `GET /housing?...`, `GET /hospitals?...`
  → each returns a JSON list of listings.
- `POST /applications`, `POST /health/reports`, `POST /property`,
  `POST /counselling`, `POST /notifications` → accepts the queued
  payload and returns 2xx on success.
- `POST /backup` → accepts a multipart file upload of the SQLite db.

Swap `API_BASE_URL` for your deployed server and these calls work
as-is.

## New feature set

**Labour marketplace** (`labour_screen.py`, `worker_profiles` /
`labour_requests` tables) — a person can post that they're a
carpenter/cleaner/electrician/etc. and available, or post that they
need one. Each post runs
`notification_service.match_worker_profile()` /
`match_labour_request()` against whatever's cached locally and
notifies the matching side immediately — this works even offline,
against the last-synced cache, and catches up on a full sync.

**Land & House listings** (`property_screen.py`,
`property_listings` / `property_watches` tables) — post a listing
with a measurement (area + unit, e.g. "1200 sqft"), price, location,
and an optional photo/model file path. A buyer sets a saved search
(type, max budget, radius) once; every new matching listing notifies
them via `notification_service.match_property_listing()`, instead of
blasting every user with every post.

**AI study doubts** (`doubt_screen.py`, `ai_service.solve_doubt()`,
`doubt_queries` / `tutors` tables) — a student types a question, it's
saved locally immediately, answered by Claude when online (queued for
later otherwise), and always paired with a locally-matched tutor
recommendation from the `tutors` table sorted by distance.

**Counselling requests** (`counselling_screen.py`,
`counselling_requests` table) — anyone can send a short note asking
for support; every user flagged `is_counsellor` in the `users` table
is notified immediately via `notification_service.notify_counsellors()`.
A counsellor can accept a request from the same screen, which notifies
the requester back. An AI triage pass (`ai_service.triage_urgency()`)
tags a request 'high' urgency for the counsellor's queue when online,
but never blocks or delays submission, and is never the sole judgment
in an actual crisis — it only orders the queue for human responders.

**AI money insights** (`money_screen.py`, `ai_service.generate_money_insight()`,
`money_insights` table) — a button on Money Tracker summarises recent
income/expense entries into a few specific, actionable observations
via Claude when online. Offline, `_offline_money_summary()` computes
a rule-based summary (biggest category, income vs. spend) from local
data only, so the button never simply fails.

**Notifications** (`notifications_screen.py`,
`notification_service.py`, `notifications` table) — a single inbox
for every alert generated above, with an unread badge on the Home
screen. Every `notify()` call writes locally first and queues for
server-side push delivery, matching the offline-first pattern used
everywhere else in the app.

### Enabling AI features

Install the Anthropic SDK (already in `requirements.txt`) and set:

```bash
export ANTHROPIC_API_KEY=your_key_here
```

Every AI call in `ai_service.py` checks for a configured client and
an active connection before calling out — with neither, doubt
questions are queued, money insights fall back to the rule-based
summary, and triage defaults to 'normal' urgency, so nothing in the
app depends on the AI features being configured.

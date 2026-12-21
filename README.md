# Flatmate Finder

A marketplace for single spots in shared flats across India. Flats post how many spots are free (1, 2 or 3) and who can apply (male, female or anyone). Seekers search, unlock contacts and chat. Posting is free; seekers pay for Seeker Pro and flats pay for Flat Boost, priced by city tier.

| Part | Stack | Folder |
| --- | --- | --- |
| API | Python 3.12, FastAPI, psycopg 3 | `api/` |
| Database | Postgres 16 + PostGIS (distance search) | `api/migrations/` |
| Web | Next.js 14 (App Router), TypeScript, plain CSS | `web/` |

## Run it locally

### Option A: Docker (easiest)

```bash
docker compose up --build
docker compose exec api python -m app.seed_demo   # optional: 10 sample vacancies
```

- Web: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs

Log in with any 10-digit Indian mobile number. In dev mode the code is always **123456**.

### Option B: without Docker

You need Postgres 16 with PostGIS, Python 3.12+ and Node 20+.

```bash
# API
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # edit DATABASE_URL if needed
python -m app.db                     # runs migrations (also runs on API start)
python -m app.seed_demo              # optional sample data
uvicorn app.main:app --reload --port 8000

# Web (new terminal)
cd web
cp .env.example .env.local
npm install
npm run dev
```

### Tests

```bash
cd api && pytest
```

Tests create and drop a `flatmate_test` database (set `TEST_DATABASE_URL` to change it). They cover login, posting, city/gender/distance search, the free unlock quota and paywall, Seeker Pro and Flat Boost purchases at tier prices, the spot counter, moderation, reports, alerts, chat and listing expiry.

## What works in this MVP

- **Phone login** with OTP (dev mode) or Firebase phone auth (`AUTH_MODE=firebase`).
- **Post a vacancy**: city (74 Indian cities seeded, tiered), locality, pincode, optional GPS pin, flat type, 1 to 3 spots, gender, room type, rent, deposit, move-in date, food, occupation, amenities, description, up to 6 photos. Max 5 live listings per user.
- **Spot counter**: "A spot got filled" counts down and closes the listing at 0; reopen with one click. Listings expire after 30 days unless renewed.
- **Search**: all of India or one city, locality or pincode text, near me (8 km radius with PostGIS), gender, spots, max rent, room, food; sorted with boosted listings first.
- **Contact unlock**: phone number hidden until unlocked; 3 free unlocks a month; then a paywall offering Seeker Pro or a single paid unlock. Unlocking opens an in-app chat.
- **Payments**: `PAYMENTS_MODE=mock` activates instantly for testing. `PAYMENTS_MODE=razorpay` creates Razorpay orders, opens Razorpay Checkout in the browser, verifies the signature on `/billing/verify`, and also handles `/webhooks/razorpay` as a backup.
- **Pricing by city tier** (paise in `api/migrations/002_seed.sql`):

  | Plan | Tier 1 (metros) | Tier 2 | Tier 3 |
  | --- | --- | --- | --- |
  | Seeker Pro, 30 days | ₹199 | ₹99 | ₹49 |
  | Flat Boost, 15 days | ₹299 | ₹149 | ₹99 |
  | Single unlock | ₹29 | ₹19 | ₹19 |

- **Demand capture**: a search with no results offers "Alert me for <city>". `/admin/metrics` ranks cities by listings and alert signups to choose Phase 2 cities.
- **Trust**: listings with broker words, phone numbers or links go to `pending_review`; 3 reports pull a listing for review; admin endpoints approve, remove or block. (Make a user admin with `update users set is_admin = true where phone = '+91…'`.)
- **Jobs**: `python -m app.jobs` (run hourly from Cloud Scheduler) expires listings, ends boosts and Pro periods, and finds new listings that match alerts.

## Going to production on GCP

1. **Database**: Cloud SQL for Postgres 16 in `asia-south1` (Mumbai); enable the `postgis` extension.
2. **API**: build `api/Dockerfile`, deploy to Cloud Run (`asia-south1`) with env vars from `.env.example`. Use Secret Manager for `JWT_SECRET` and the Razorpay keys. Connect to Cloud SQL with the Cloud SQL connector.
3. **Web**: build `web/Dockerfile` with `NEXT_PUBLIC_API_URL=https://api.<your-domain>` and deploy to Cloud Run, or host on Vercel.
4. **Login**: create a Firebase project, enable Phone sign-in, set `AUTH_MODE=firebase`, and add the Firebase web SDK to `web/app/login` (the API endpoint `/auth/firebase` is ready).
5. **Photos**: create a bucket, set `STORAGE_MODE=gcs` and `GCS_BUCKET`, put Cloud CDN in front.
6. **Payments**: once Razorpay activates your account, set `PAYMENTS_MODE=razorpay`, the live keys, and add the webhook URL `https://api.<your-domain>/webhooks/razorpay` for `order.paid`, `payment.captured` and `payment.failed`.
7. **Jobs**: Cloud Run job running `python -m app.jobs`, triggered hourly by Cloud Scheduler.

## Next on the roadmap

- Firebase login screen in the web app; push/WhatsApp sending for alerts (hook is in `app/jobs.py`)
- Map pin picker (Google Maps) on the post form
- City and locality landing pages for Google search
- Auto-renewing Seeker Pro with Razorpay Subscriptions
- Admin web panel (API endpoints exist under `/admin`)
- Gemini on Vertex AI for photo and text moderation (`app/moderation.py`)
- Android app on the same API

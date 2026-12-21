"""Scheduled jobs. Run with `python -m app.jobs` from Cloud Scheduler (or cron) every hour."""
import logging

import psycopg
from psycopg.rows import dict_row

from .config import get_settings

log = logging.getLogger("flatmate.jobs")


def run(database_url: str | None = None) -> dict:
    url = database_url or get_settings().database_url
    with psycopg.connect(url, row_factory=dict_row) as conn:
        expired = conn.execute(
            "update listings set status = 'expired' where status = 'active' and expires_at <= now()"
        ).rowcount
        ended_boosts = conn.execute(
            "update listings set boosted_until = null where boosted_until is not null and boosted_until <= now()"
        ).rowcount
        ended_subs = conn.execute(
            "update subscriptions set status = 'expired' where status = 'active' and current_period_end <= now()"
        ).rowcount
        # New listings in the last hour that match a city alert. Hook a push/email/WhatsApp sender here.
        matches = conn.execute(
            """select a.user_id, u.phone, l.id as listing_id, c.name as city, l.locality
               from city_alerts a join users u on u.id = a.user_id
               join listings l on l.city_id = a.city_id and l.status = 'active'
                 and l.created_at > now() - interval '1 hour'
               join cities c on c.id = l.city_id
               where (a.filters->>'max_rent' is null or l.rent_per_person <= (a.filters->>'max_rent')::int)
                 and (a.filters->>'gender' is null or l.gender_pref in (a.filters->>'gender', 'any'))"""
        ).fetchall()
        for m in matches:
            log.info("ALERT %s: new vacancy in %s, %s (%s)", m["phone"], m["locality"], m["city"], m["listing_id"])
    result = {"expired": expired, "ended_boosts": ended_boosts, "ended_subscriptions": ended_subs, "alerts": len(matches)}
    log.info("jobs: %s", result)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())

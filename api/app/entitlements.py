"""What a user is allowed to do right now: Pro status and free unlock quota."""
import psycopg

from .config import get_settings


def active_pro(conn: psycopg.Connection, user_id) -> dict | None:
    return conn.execute(
        """select s.id, s.plan_id, s.current_period_end from subscriptions s
           join plans p on p.id = s.plan_id
           where s.user_id = %s and p.kind = 'subscription' and s.status = 'active'
             and s.current_period_end > now()
           order by s.current_period_end desc limit 1""",
        (user_id,),
    ).fetchone()


def free_unlocks_used(conn: psycopg.Connection, user_id) -> int:
    row = conn.execute(
        """select count(*) as n from contact_unlocks
           where user_id = %s and not paid and created_at >= date_trunc('month', now())""",
        (user_id,),
    ).fetchone()
    return row["n"]


def status(conn: psycopg.Connection, user_id) -> dict:
    pro = active_pro(conn, user_id)
    used = free_unlocks_used(conn, user_id)
    limit = get_settings().free_unlocks_per_month
    return {
        "is_pro": pro is not None,
        "pro_until": pro["current_period_end"] if pro else None,
        "free_unlocks_used": used,
        "free_unlocks_limit": limit,
        "free_unlocks_left": None if pro else max(0, limit - used),
    }

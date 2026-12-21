"""Cities, profile, alerts, reports, chat and admin."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .. import entitlements
from ..auth import AdminUser, Conn, CurrentUser

router = APIRouter()


# ---------- Cities ----------
class CityIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    state: str = Field(min_length=2, max_length=60)
    lat: float | None = Field(default=None, ge=6, le=38)
    lng: float | None = Field(default=None, ge=68, le=98)


@router.get("/cities", tags=["cities"])
def cities(conn: Conn, q: str | None = Query(default=None, max_length=60), with_listings: bool = False):
    where, p = [], {}
    if q:
        where.append("lower(c.name) like %(q)s")
        p["q"] = q.strip().lower() + "%"
    having = "having count(l.id) > 0" if with_listings else ""
    return conn.execute(
        f"""select c.id, c.name, c.state, c.tier, c.is_focus, c.lat, c.lng, count(l.id) as active_listings
            from cities c left join listings l on l.city_id = c.id and l.status = 'active' and l.expires_at > now()
            {"where " + " and ".join(where) if where else ""}
            group by c.id {having}
            order by c.tier, count(l.id) desc, c.name limit 100""",
        p,
    ).fetchall()


@router.post("/cities", tags=["cities"], status_code=201)
def add_city(body: CityIn, conn: Conn, user: CurrentUser):
    """Any logged-in user can add a city we don't have yet (tier 3 by default)."""
    name = body.name.strip().title()
    row = conn.execute(
        """insert into cities (name, state, lat, lng) values (%s, %s, %s, %s)
           on conflict (name, state) do update set name = excluded.name
           returning id, name, state, tier, is_focus, lat, lng""",
        (name, body.state.strip().title(), body.lat, body.lng),
    ).fetchone()
    return row


# ---------- Profile ----------
class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=60)
    gender: Literal["male", "female", "other"] | None = None
    lifestyle: dict[str, str] | None = None


@router.get("/me", tags=["me"])
def me(conn: Conn, user: CurrentUser):
    return {**user, "entitlements": entitlements.status(conn, user["id"])}


@router.patch("/me", tags=["me"])
def update_me(body: ProfilePatch, conn: Conn, user: CurrentUser):
    changes = body.model_dump(exclude_unset=True)
    if "lifestyle" in changes:
        allowed = {"food", "smoking", "drinking", "sleep", "wfh", "pets", "guests"}
        changes["lifestyle"] = {k: v[:30] for k, v in changes["lifestyle"].items() if k in allowed}
        from psycopg.types.json import Jsonb
        changes["lifestyle"] = Jsonb(changes["lifestyle"])
    if changes:
        sets = ", ".join(f"{k} = %({k})s" for k in changes)
        conn.execute(f"update users set {sets} where id = %(id)s", {**changes, "id": user["id"]})
    row = conn.execute(
        "select id, phone, name, gender, lifestyle, is_verified, is_admin from users where id = %s", (user["id"],)
    ).fetchone()
    return {**row, "entitlements": entitlements.status(conn, user["id"])}


# ---------- Alerts (demand capture) ----------
class AlertIn(BaseModel):
    city_id: int
    gender: Literal["male", "female"] | None = None
    max_rent: int | None = Field(default=None, ge=500)


@router.post("/alerts", tags=["alerts"], status_code=201)
def create_alert(body: AlertIn, conn: Conn, user: CurrentUser):
    from psycopg.types.json import Jsonb
    if not conn.execute("select 1 from cities where id = %s", (body.city_id,)).fetchone():
        raise HTTPException(400, "Unknown city")
    filters = {k: v for k, v in body.model_dump().items() if k != "city_id" and v is not None}
    return conn.execute(
        """insert into city_alerts (user_id, city_id, filters) values (%s, %s, %s)
           on conflict (user_id, city_id) do update set filters = excluded.filters
           returning id, city_id, filters, created_at""",
        (user["id"], body.city_id, Jsonb(filters)),
    ).fetchone()


@router.get("/me/alerts", tags=["alerts"])
def my_alerts(conn: Conn, user: CurrentUser):
    return conn.execute(
        """select a.id, a.city_id, c.name as city, a.filters, a.created_at from city_alerts a
           join cities c on c.id = a.city_id where a.user_id = %s order by a.created_at desc""",
        (user["id"],),
    ).fetchall()


@router.delete("/alerts/{alert_id}", tags=["alerts"], status_code=204)
def delete_alert(alert_id: str, conn: Conn, user: CurrentUser):
    conn.execute("delete from city_alerts where id = %s and user_id = %s", (alert_id, user["id"]))


# ---------- Reports ----------
class ReportIn(BaseModel):
    listing_id: str
    reason: Literal["fake", "broker", "already_filled", "wrong_info", "harassment", "other"]
    details: str | None = Field(default=None, max_length=500)


@router.post("/reports", tags=["reports"], status_code=201)
def report(body: ReportIn, conn: Conn, user: CurrentUser):
    owner = conn.execute("select owner_id from listings where id = %s", (body.listing_id,)).fetchone()
    if not owner:
        raise HTTPException(404, "Listing not found")
    reason = body.reason + (f": {body.details}" if body.details else "")
    conn.execute(
        "insert into reports (reporter_id, listing_id, reported_user_id, reason) values (%s, %s, %s, %s)",
        (user["id"], body.listing_id, owner["owner_id"], reason),
    )
    # Three open reports pull a listing for review automatically.
    conn.execute(
        """update listings set status = 'pending_review' where id = %s and status = 'active'
           and (select count(*) from reports where listing_id = %s and status = 'open') >= 3""",
        (body.listing_id, body.listing_id),
    )
    return {"ok": True}


# ---------- Chat ----------
class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.get("/conversations", tags=["chat"])
def conversations(conn: Conn, user: CurrentUser):
    return conn.execute(
        """select cv.id, cv.listing_id, l.locality, c.name as city, l.flat_type,
             case when cv.owner_id = %(u)s then coalesce(su.name, 'Seeker') else l.contact_name end as other_name,
             (select body from messages m where m.conversation_id = cv.id order by m.id desc limit 1) as last_message,
             (select created_at from messages m where m.conversation_id = cv.id order by m.id desc limit 1) as last_at
           from conversations cv join listings l on l.id = cv.listing_id join cities c on c.id = l.city_id
           join users su on su.id = cv.seeker_id
           where cv.owner_id = %(u)s or cv.seeker_id = %(u)s
           order by last_at desc nulls last, cv.created_at desc""",
        {"u": user["id"]},
    ).fetchall()


def _conv(conn, conv_id: str, user: dict) -> dict:
    cv = conn.execute("select * from conversations where id = %s", (conv_id,)).fetchone()
    if not cv or str(user["id"]) not in (str(cv["owner_id"]), str(cv["seeker_id"])):
        raise HTTPException(404, "Conversation not found")
    return cv


@router.get("/conversations/{conv_id}/messages", tags=["chat"])
def messages(conv_id: str, conn: Conn, user: CurrentUser, after: int = 0):
    _conv(conn, conv_id, user)
    rows = conn.execute(
        """select id, sender_id, body, created_at from messages
           where conversation_id = %s and id > %s order by id limit 200""",
        (conv_id, after),
    ).fetchall()
    return [{**r, "mine": str(r["sender_id"]) == str(user["id"])} for r in rows]


@router.post("/conversations/{conv_id}/messages", tags=["chat"], status_code=201)
def send(conv_id: str, body: MessageIn, conn: Conn, user: CurrentUser):
    _conv(conn, conv_id, user)
    return conn.execute(
        "insert into messages (conversation_id, sender_id, body) values (%s, %s, %s) returning id, body, created_at",
        (conv_id, user["id"], body.body.strip()),
    ).fetchone()


# ---------- Admin ----------
@router.get("/admin/review", tags=["admin"])
def review_queue(conn: Conn, admin: AdminUser):
    return conn.execute(
        """select l.id, c.name as city, l.locality, l.description, l.contact_name, l.created_at,
             (select count(*) from reports r where r.listing_id = l.id and r.status = 'open') as open_reports
           from listings l join cities c on c.id = l.city_id
           where l.status = 'pending_review' order by l.created_at""",
    ).fetchall()


class ReviewIn(BaseModel):
    action: Literal["approve", "remove"]
    block_owner: bool = False


@router.post("/admin/listings/{listing_id}/review", tags=["admin"])
def review(listing_id: str, body: ReviewIn, conn: Conn, admin: AdminUser):
    row = conn.execute("select owner_id from listings where id = %s", (listing_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Listing not found")
    conn.execute(
        "update listings set status = %s where id = %s",
        ("active" if body.action == "approve" else "removed", listing_id),
    )
    conn.execute(
        "update reports set status = %s where listing_id = %s and status = 'open'",
        ("dismissed" if body.action == "approve" else "actioned", listing_id),
    )
    if body.block_owner:
        conn.execute("update users set is_blocked = true where id = %s", (row["owner_id"],))
    return {"ok": True}


@router.get("/admin/metrics", tags=["admin"])
def metrics(conn: Conn, admin: AdminUser):
    return conn.execute(
        """select c.name as city, c.tier, c.is_focus,
             count(distinct l.id) filter (where l.status = 'active' and l.expires_at > now()) as active_listings,
             count(distinct a.id) as alert_signups
           from cities c left join listings l on l.city_id = c.id left join city_alerts a on a.city_id = c.id
           group by c.id order by active_listings desc, alert_signups desc limit 100""",
    ).fetchall()

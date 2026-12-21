"""Plans, checkout and Razorpay.

Phase 1 sells every product as a one-time Razorpay order (works with UPI, cards,
netbanking). Seeker Pro buys 30 days; auto-renewing Razorpay Subscriptions can
replace it later without changing the entitlement tables.
"""
import hashlib
import hmac
import json
import uuid
from typing import Literal

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from ..auth import Conn, CurrentUser
from ..config import get_settings

router = APIRouter(tags=["billing"])
RAZORPAY_API = "https://api.razorpay.com/v1"
Product = Literal["seeker_pro", "flat_boost", "unlock"]


def _tier(conn, city_id: int | None) -> int:
    if not city_id:
        return 1
    row = conn.execute("select tier from cities where id = %s", (city_id,)).fetchone()
    if not row:
        raise HTTPException(400, "Unknown city")
    return row["tier"]


@router.get("/plans")
def plans(conn: Conn, city_id: int | None = None):
    tier = _tier(conn, city_id)
    rows = conn.execute(
        "select id, kind, tier, name, price_paise, period_days from plans where tier = %s order by price_paise",
        (tier,),
    ).fetchall()
    return {"tier": tier, "plans": rows}


class CheckoutIn(BaseModel):
    product: Product
    city_id: int | None = None
    listing_id: str | None = None


def _activate(conn, payment: dict) -> None:
    """Grant what a paid payment bought. Safe to call more than once."""
    if payment["status"] == "paid":
        return
    plan = conn.execute("select * from plans where id = %s", (payment["plan_id"],)).fetchone()
    conn.execute("update payments set status = 'paid' where id = %s", (payment["id"],))
    if plan["kind"] == "subscription":
        # Extend from the later of now or the current Pro end date.
        conn.execute(
            """insert into subscriptions (user_id, plan_id, provider_ref, status, current_period_end)
               values (%(u)s, %(p)s, %(ref)s, 'active', greatest(now(), coalesce((
                 select max(current_period_end) from subscriptions
                 where user_id = %(u)s and status = 'active'), now())) + make_interval(days => %(d)s))""",
            {"u": payment["user_id"], "p": plan["id"], "ref": payment["provider_order_id"], "d": plan["period_days"]},
        )
    elif plan["kind"] == "boost":
        conn.execute(
            """update listings set boosted_until = greatest(now(), coalesce(boosted_until, now()))
                 + make_interval(days => %s) where id = %s""",
            (plan["period_days"], payment["listing_id"]),
        )
    elif plan["kind"] == "unlock":
        conn.execute(
            """insert into contact_unlocks (user_id, listing_id, paid) values (%s, %s, true)
               on conflict (user_id, listing_id) do update set paid = true""",
            (payment["user_id"], payment["listing_id"]),
        )
        owner = conn.execute("select owner_id from listings where id = %s", (payment["listing_id"],)).fetchone()
        conn.execute(
            """insert into conversations (listing_id, seeker_id, owner_id) values (%s, %s, %s)
               on conflict (listing_id, seeker_id) do nothing""",
            (payment["listing_id"], payment["user_id"], owner["owner_id"]),
        )


@router.post("/billing/checkout")
def checkout(body: CheckoutIn, conn: Conn, user: CurrentUser):
    s = get_settings()
    city_id = body.city_id
    if body.product in ("flat_boost", "unlock"):
        if not body.listing_id:
            raise HTTPException(400, "listing_id is required")
        listing = conn.execute(
            "select owner_id, city_id, status from listings where id = %s", (body.listing_id,)
        ).fetchone()
        if not listing or listing["status"] != "active":
            raise HTTPException(404, "Listing not found")
        if body.product == "flat_boost" and str(listing["owner_id"]) != str(user["id"]):
            raise HTTPException(403, "You can only boost your own listing")
        city_id = listing["city_id"]
    tier = _tier(conn, city_id)
    plan = conn.execute("select * from plans where id = %s", (f"{body.product}_t{tier}",)).fetchone()

    if s.payments_mode == "mock":
        order_id = f"mock_order_{uuid.uuid4().hex[:16]}"
    else:
        if not (s.razorpay_key_id and s.razorpay_key_secret):
            raise HTTPException(500, "Razorpay keys are not configured")
        r = httpx.post(
            f"{RAZORPAY_API}/orders",
            auth=(s.razorpay_key_id, s.razorpay_key_secret),
            json={"amount": plan["price_paise"], "currency": "INR", "notes": {"plan": plan["id"], "user": str(user["id"])}},
            timeout=15,
        )
        if r.status_code >= 300:
            raise HTTPException(502, "Payment provider error. Try again.")
        order_id = r.json()["id"]

    payment = conn.execute(
        """insert into payments (user_id, plan_id, listing_id, provider_order_id, amount_paise, status)
           values (%s, %s, %s, %s, %s, 'created') returning *""",
        (user["id"], plan["id"], body.listing_id, order_id, plan["price_paise"]),
    ).fetchone()

    if s.payments_mode == "mock":
        _activate(conn, payment)
        return {"mode": "mock", "status": "paid", "plan": plan}
    return {
        "mode": "razorpay",
        "key_id": s.razorpay_key_id,
        "order_id": order_id,
        "amount": plan["price_paise"],
        "currency": "INR",
        "name": "Flatmate Finder",
        "description": plan["name"],
        "prefill": {"contact": user["phone"]},
    }


class VerifyIn(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


@router.post("/billing/verify")
def verify(body: VerifyIn, conn: Conn, user: CurrentUser):
    """Called by the browser after Razorpay Checkout succeeds."""
    s = get_settings()
    expected = hmac.new(
        (s.razorpay_key_secret or "").encode(),
        f"{body.razorpay_order_id}|{body.razorpay_payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, body.razorpay_signature):
        raise HTTPException(400, "Payment signature mismatch")
    payment = conn.execute(
        "select * from payments where provider_order_id = %s and user_id = %s for update",
        (body.razorpay_order_id, user["id"]),
    ).fetchone()
    if not payment:
        raise HTTPException(404, "Order not found")
    conn.execute(
        "update payments set provider_payment_id = %s where id = %s", (body.razorpay_payment_id, payment["id"])
    )
    _activate(conn, payment)
    return {"status": "paid"}


@router.post("/webhooks/razorpay", include_in_schema=False)
async def webhook(request: Request, conn: Conn, x_razorpay_signature: str = Header(default="")):
    """Backup path: activates paid orders even if the browser closed before /billing/verify."""
    s = get_settings()
    raw = await request.body()
    expected = hmac.new((s.razorpay_webhook_secret or "").encode(), raw, hashlib.sha256).hexdigest()
    if not s.razorpay_webhook_secret or not hmac.compare_digest(expected, x_razorpay_signature):
        raise HTTPException(400, "Bad signature")
    event = json.loads(raw)
    if event.get("event") in ("order.paid", "payment.captured"):
        pay = event["payload"]["payment"]["entity"]
        payment = conn.execute(
            "select * from payments where provider_order_id = %s for update", (pay["order_id"],)
        ).fetchone()
        if payment:
            conn.execute("update payments set provider_payment_id = %s where id = %s", (pay["id"], payment["id"]))
            _activate(conn, payment)
    elif event.get("event") == "payment.failed":
        pay = event["payload"]["payment"]["entity"]
        conn.execute(
            "update payments set status = 'failed' where provider_order_id = %s and status = 'created'",
            (pay["order_id"],),
        )
    return {"ok": True}

from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from .. import entitlements
from ..auth import Conn, CurrentUser, OptionalUser, normalise_phone
from ..config import get_settings
from ..moderation import needs_review

router = APIRouter(tags=["listings"])

FlatType = Literal["1BHK", "2BHK", "3BHK", "4BHK", "5BHK+"]
AMENITIES = {
    "wifi", "ac", "washing_machine", "fridge", "cook", "maid",
    "parking", "gym", "power_backup", "lift", "furnished", "geyser",
}

PUBLIC_COLS = """
  l.id, l.city_id, c.name as city, c.state, c.tier, l.locality, l.pincode, l.lat, l.lng,
  l.flat_type, l.spots_total, l.spots_free, l.gender_pref, l.room_type, l.rent_per_person,
  l.deposit, l.available_from, l.occupation_pref, l.food_pref, l.amenities, l.description,
  l.contact_name, l.status, l.boosted_until, l.views, l.expires_at, l.created_at, l.owner_id,
  (l.boosted_until is not null and l.boosted_until > now()) as is_boosted,
  coalesce((select array_agg(p.path order by p.position) from listing_photos p where p.listing_id = l.id), '{}') as photos
"""


class ListingIn(BaseModel):
    city_id: int
    locality: str = Field(min_length=2, max_length=120)
    pincode: str | None = Field(default=None, pattern=r"^[1-9]\d{5}$")
    lat: float | None = Field(default=None, ge=6, le=38)
    lng: float | None = Field(default=None, ge=68, le=98)
    flat_type: FlatType
    spots_total: int = Field(ge=1, le=3)
    gender_pref: Literal["male", "female", "any"]
    room_type: Literal["private", "sharing"]
    rent_per_person: int = Field(ge=500, le=500000)
    deposit: int | None = Field(default=None, ge=0, le=5000000)
    available_from: date | None = None
    occupation_pref: Literal["working", "student", "any"] = "any"
    food_pref: Literal["any", "veg", "nonveg_ok"] = "any"
    amenities: list[str] = []
    description: str | None = Field(default=None, max_length=1500)
    contact_name: str = Field(min_length=2, max_length=60)
    contact_phone: str

    @field_validator("contact_phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalise_phone(v)

    @field_validator("amenities")
    @classmethod
    def _amen(cls, v: list[str]) -> list[str]:
        bad = set(v) - AMENITIES
        if bad:
            raise ValueError(f"Unknown amenities: {', '.join(sorted(bad))}")
        return sorted(set(v))

    @field_validator("available_from")
    @classmethod
    def _date(cls, v: date | None) -> date | None:
        if v and v > date.today() + timedelta(days=120):
            raise ValueError("Move-in date must be within the next 4 months")
        return v


class ListingPatch(BaseModel):
    locality: str | None = Field(default=None, min_length=2, max_length=120)
    rent_per_person: int | None = Field(default=None, ge=500, le=500000)
    deposit: int | None = Field(default=None, ge=0)
    spots_free: int | None = Field(default=None, ge=0, le=3)
    available_from: date | None = None
    description: str | None = Field(default=None, max_length=1500)
    amenities: list[str] | None = None
    gender_pref: Literal["male", "female", "any"] | None = None

    @model_validator(mode="after")
    def _amen(self):
        if self.amenities is not None:
            bad = set(self.amenities) - AMENITIES
            if bad:
                raise ValueError(f"Unknown amenities: {', '.join(sorted(bad))}")
        return self


def _shape(row: dict, viewer: dict | None, unlocked: bool) -> dict:
    out = dict(row)
    is_owner = viewer is not None and str(viewer["id"]) == str(row["owner_id"])
    out["is_owner"] = is_owner
    out["contact_unlocked"] = is_owner or unlocked
    out["contact_phone"] = row.get("contact_phone") if (is_owner or unlocked) else None
    out.pop("owner_id", None)
    base = get_settings().public_base_url.rstrip("/")
    out["photos"] = [p if p.startswith("http") else f"{base}/{p}" for p in (row.get("photos") or [])]
    return out


def _get(conn, listing_id, with_phone=False) -> dict:
    cols = PUBLIC_COLS + (", l.contact_phone" if with_phone else "")
    row = conn.execute(
        f"select {cols} from listings l join cities c on c.id = l.city_id where l.id = %s", (str(listing_id),)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Listing not found")
    return row


@router.get("/listings")
def search(
    conn: Conn,
    viewer: OptionalUser,
    city_id: int | None = None,
    q: str | None = Query(default=None, max_length=80, description="Locality or pincode"),
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float = Query(default=5, gt=0, le=50),
    gender: Literal["male", "female"] | None = None,
    min_spots: int = Query(default=1, ge=1, le=3),
    max_rent: int | None = Query(default=None, ge=500),
    room_type: Literal["private", "sharing"] | None = None,
    food: Literal["veg", "nonveg_ok"] | None = None,
    occupation: Literal["working", "student"] | None = None,
    sort: Literal["relevant", "newest", "rent_low", "nearest"] = "relevant",
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=20, ge=1, le=50),
):
    where = ["l.status = 'active'", "l.expires_at > now()", "l.spots_free >= %(min_spots)s"]
    p: dict = {"min_spots": min_spots}
    if city_id:
        where.append("l.city_id = %(city_id)s")
        p["city_id"] = city_id
    if q:
        if q.strip().isdigit():
            where.append("l.pincode like %(pin)s")
            p["pin"] = q.strip() + "%"
        else:
            where.append("l.locality ilike %(q)s")
            p["q"] = f"%{q.strip()}%"
    near = lat is not None and lng is not None
    if near:
        where.append("st_dwithin(l.location, st_makepoint(%(lng)s, %(lat)s)::geography, %(radius)s)")
        p.update(lat=lat, lng=lng, radius=radius_km * 1000)
    if gender:
        where.append("l.gender_pref in (%(gender)s, 'any')")
        p["gender"] = gender
    if max_rent:
        where.append("l.rent_per_person <= %(max_rent)s")
        p["max_rent"] = max_rent
    if room_type:
        where.append("l.room_type = %(room_type)s")
        p["room_type"] = room_type
    if food == "veg":
        where.append("l.food_pref in ('veg', 'any')")
    elif food == "nonveg_ok":
        where.append("l.food_pref in ('nonveg_ok', 'any')")
    if occupation:
        where.append("l.occupation_pref in (%(occ)s, 'any')")
        p["occ"] = occupation

    dist = "st_distance(l.location, st_makepoint(%(lng)s, %(lat)s)::geography)" if near else "null"
    order = {
        "relevant": "is_boosted desc, l.created_at desc",
        "newest": "l.created_at desc",
        "rent_low": "l.rent_per_person asc, l.created_at desc",
        "nearest": f"{dist} asc nulls last" if near else "l.created_at desc",
    }[sort]
    w = " and ".join(where)
    total = conn.execute(f"select count(*) as n from listings l where {w}", p).fetchone()["n"]
    p.update(limit=page_size, offset=(page - 1) * page_size)
    rows = conn.execute(
        f"""select {PUBLIC_COLS}, {dist} as distance_m
            from listings l join cities c on c.id = l.city_id
            where {w} order by {order} limit %(limit)s offset %(offset)s""",
        p,
    ).fetchall()

    unlocked: set[str] = set()
    if viewer and rows:
        ids = [str(r["id"]) for r in rows]
        unlocked = {
            str(r["listing_id"])
            for r in conn.execute(
                "select listing_id from contact_unlocks where user_id = %s and listing_id = any(%s::uuid[])",
                (viewer["id"], ids),
            ).fetchall()
        }
    items = [_shape(r, viewer, str(r["id"]) in unlocked) for r in rows]
    # Phone is only returned on the detail/unlock endpoints, never in search results.
    for it in items:
        it["contact_phone"] = None
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/listings/{listing_id}")
def detail(listing_id: str, conn: Conn, viewer: OptionalUser):
    row = _get(conn, listing_id, with_phone=True)
    is_owner = viewer is not None and str(viewer["id"]) == str(row["owner_id"])
    if row["status"] != "active" and not is_owner and not (viewer and viewer["is_admin"]):
        raise HTTPException(404, "This vacancy is no longer available")
    unlocked = False
    if viewer:
        unlocked = bool(conn.execute(
            "select 1 from contact_unlocks where user_id = %s and listing_id = %s", (viewer["id"], listing_id)
        ).fetchone())
    if not is_owner:
        conn.execute("update listings set views = views + 1 where id = %s", (listing_id,))
    return _shape(row, viewer, unlocked)


@router.post("/listings", status_code=201)
def create(body: ListingIn, conn: Conn, user: CurrentUser):
    s = get_settings()
    city = conn.execute("select id, lat, lng from cities where id = %s", (body.city_id,)).fetchone()
    if not city:
        raise HTTPException(400, "Unknown city")
    active = conn.execute(
        "select count(*) as n from listings where owner_id = %s and status in ('active', 'pending_review')",
        (user["id"],),
    ).fetchone()["n"]
    if active >= 5:
        raise HTTPException(429, "You can have up to 5 live vacancies. Close one to post another.")
    lat, lng = (body.lat, body.lng) if body.lat and body.lng else (city["lat"], city["lng"])
    status = "pending_review" if needs_review(body.description, body.locality) else "active"
    row = conn.execute(
        """insert into listings (owner_id, city_id, locality, pincode, lat, lng, flat_type, spots_total,
             spots_free, gender_pref, room_type, rent_per_person, deposit, available_from, occupation_pref,
             food_pref, amenities, description, contact_name, contact_phone, status, expires_at)
           values (%(owner)s, %(city_id)s, %(locality)s, %(pincode)s, %(lat)s, %(lng)s, %(flat_type)s,
             %(spots_total)s, %(spots_total)s, %(gender_pref)s, %(room_type)s, %(rent_per_person)s,
             %(deposit)s, %(available_from)s, %(occupation_pref)s, %(food_pref)s, %(amenities)s,
             %(description)s, %(contact_name)s, %(contact_phone)s, %(status)s,
             now() + make_interval(days => %(days)s))
           returning id""",
        {**body.model_dump(), "owner": user["id"], "lat": lat, "lng": lng, "status": status,
         "locality": body.locality.strip(), "days": s.listing_days},
    ).fetchone()
    return _shape(_get(conn, row["id"], with_phone=True), user, False)


def _owned(conn, listing_id: str, user: dict) -> dict:
    row = _get(conn, listing_id, with_phone=True)
    if str(row["owner_id"]) != str(user["id"]) and not user["is_admin"]:
        raise HTTPException(403, "Not your listing")
    return row


@router.patch("/listings/{listing_id}")
def update(listing_id: str, body: ListingPatch, conn: Conn, user: CurrentUser):
    row = _owned(conn, listing_id, user)
    changes = body.model_dump(exclude_unset=True)
    if "spots_free" in changes and changes["spots_free"] > row["spots_total"]:
        raise HTTPException(400, "Free spots can't be more than total spots")
    if not changes:
        return _shape(row, user, False)
    sets = ", ".join(f"{k} = %({k})s" for k in changes)
    status_sql = ""
    if "spots_free" in changes:
        status_sql = ", status = case when %(spots_free)s = 0 then 'filled' when status = 'filled' then 'active' else status end"
    if needs_review(changes.get("description"), changes.get("locality")):
        status_sql = ", status = 'pending_review'"
    conn.execute(
        f"update listings set {sets}{status_sql}, updated_at = now() where id = %(id)s",
        {**changes, "id": listing_id},
    )
    return _shape(_get(conn, listing_id, with_phone=True), user, False)


@router.post("/listings/{listing_id}/fill-spot")
def fill_spot(listing_id: str, conn: Conn, user: CurrentUser):
    """One spot got filled: count down, and close the listing at zero."""
    row = _owned(conn, listing_id, user)
    if row["spots_free"] == 0:
        raise HTTPException(400, "All spots are already filled")
    conn.execute(
        """update listings set spots_free = spots_free - 1,
             status = case when spots_free - 1 = 0 then 'filled' else status end, updated_at = now()
           where id = %s""",
        (listing_id,),
    )
    return _shape(_get(conn, listing_id, with_phone=True), user, False)


@router.post("/listings/{listing_id}/renew")
def renew(listing_id: str, conn: Conn, user: CurrentUser):
    row = _owned(conn, listing_id, user)
    if row["status"] not in ("active", "expired"):
        raise HTTPException(400, "Only live or expired listings can be renewed")
    conn.execute(
        """update listings set status = 'active', expires_at = now() + make_interval(days => %s),
             updated_at = now() where id = %s""",
        (get_settings().listing_days, listing_id),
    )
    return _shape(_get(conn, listing_id, with_phone=True), user, False)


@router.delete("/listings/{listing_id}", status_code=204)
def remove(listing_id: str, conn: Conn, user: CurrentUser):
    _owned(conn, listing_id, user)
    conn.execute("update listings set status = 'removed', updated_at = now() where id = %s", (listing_id,))


@router.post("/listings/{listing_id}/unlock")
def unlock(listing_id: str, conn: Conn, user: CurrentUser):
    row = _get(conn, listing_id, with_phone=True)
    if row["status"] != "active":
        raise HTTPException(404, "This vacancy is no longer available")
    if str(row["owner_id"]) == str(user["id"]):
        return _shape(row, user, True)
    already = conn.execute(
        "select 1 from contact_unlocks where user_id = %s and listing_id = %s", (user["id"], listing_id)
    ).fetchone()
    if not already:
        ent = entitlements.status(conn, user["id"])
        if not ent["is_pro"] and ent["free_unlocks_left"] == 0:
            raise HTTPException(
                402,
                {"code": "upgrade_required", "message": "You've used your free contacts this month.",
                 "city_tier": row["tier"]},
            )
        conn.execute(
            "insert into contact_unlocks (user_id, listing_id) values (%s, %s) on conflict do nothing",
            (user["id"], listing_id),
        )
        conn.execute(
            """insert into conversations (listing_id, seeker_id, owner_id) values (%s, %s, %s)
               on conflict (listing_id, seeker_id) do nothing""",
            (listing_id, user["id"], row["owner_id"]),
        )
    out = _shape(row, user, True)
    out["entitlements"] = entitlements.status(conn, user["id"])
    return out


@router.get("/me/listings")
def my_listings(conn: Conn, user: CurrentUser):
    rows = conn.execute(
        f"""select {PUBLIC_COLS}, l.contact_phone,
              (select count(*) from contact_unlocks u where u.listing_id = l.id) as unlocks
            from listings l join cities c on c.id = l.city_id
            where l.owner_id = %s and l.status <> 'removed' order by l.created_at desc""",
        (user["id"],),
    ).fetchall()
    return [_shape(r, user, True) | {"unlocks": r["unlocks"]} for r in rows]

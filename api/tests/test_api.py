from conftest import login


def city_id(client, name):
    return next(c["id"] for c in client.get("/cities", params={"q": name}).json() if c["name"] == name)


def listing_body(cid, **over):
    body = {
        "city_id": cid, "locality": "Baner", "pincode": "411045", "lat": 18.559, "lng": 73.787,
        "flat_type": "3BHK", "spots_total": 2, "gender_pref": "male", "room_type": "private",
        "rent_per_person": 11000, "deposit": 25000, "amenities": ["wifi", "ac"],
        "description": "Quiet flat near the IT park", "contact_name": "Rohit", "contact_phone": "9876543210",
    }
    return body | over


def test_cities_seeded(client):
    rows = client.get("/cities").json()
    assert len(rows) >= 70
    pune = next(c for c in rows if c["name"] == "Pune")
    assert pune["tier"] == 1


def test_login_rejects_bad_phone_and_code(client):
    assert client.post("/auth/otp/request", json={"phone": "12345"}).status_code == 422
    client.post("/auth/otp/request", json={"phone": "9000000001"})
    assert client.post("/auth/otp/verify", json={"phone": "9000000001", "code": "000000"}).status_code == 400


def test_post_search_unlock_and_paywall(client):
    owner = login(client, "9000000010")
    seeker = login(client, "9000000011")
    pune = city_id(client, "Pune")

    r = client.post("/listings", json=listing_body(pune), headers=owner)
    assert r.status_code == 201, r.text
    lid = r.json()["id"]
    assert r.json()["status"] == "active" and r.json()["spots_free"] == 2
    assert r.json()["contact_phone"] == "+919876543210"  # owner sees own number

    # Public search hides the phone; gender filter keeps 'male' listing for male seekers only
    res = client.get("/listings", params={"city_id": pune, "gender": "male"}).json()
    assert any(i["id"] == lid for i in res["items"])
    assert all(i["contact_phone"] is None for i in res["items"])
    assert not any(i["id"] == lid for i in client.get("/listings", params={"city_id": pune, "gender": "female"}).json()["items"])

    # Distance search: 3 km from Baner finds it, from Viman Nagar (~14 km) does not
    near = client.get("/listings", params={"lat": 18.56, "lng": 73.79, "radius_km": 3}).json()
    far = client.get("/listings", params={"lat": 18.5679, "lng": 73.9143, "radius_km": 3}).json()
    assert any(i["id"] == lid for i in near["items"]) and not any(i["id"] == lid for i in far["items"])

    # Detail for an anonymous user hides the phone
    assert client.get(f"/listings/{lid}").json()["contact_phone"] is None

    # Make 3 more listings, unlock 3 free, the 4th asks to upgrade
    ids = [lid] + [client.post("/listings", json=listing_body(pune, locality=f"Aundh {n}"), headers=owner).json()["id"] for n in range(3)]
    for i in ids[:3]:
        r = client.post(f"/listings/{i}/unlock", headers=seeker)
        assert r.status_code == 200 and r.json()["contact_phone"] == "+919876543210"
    assert client.post(f"/listings/{ids[0]}/unlock", headers=seeker).status_code == 200  # re-unlock is free
    r = client.post(f"/listings/{ids[3]}/unlock", headers=seeker)
    assert r.status_code == 402 and r.json()["detail"]["code"] == "upgrade_required"

    # Buy Seeker Pro (mock payments) at Pune's tier-1 price, then unlock works
    plans = client.get("/plans", params={"city_id": pune}).json()
    assert {p["id"]: p["price_paise"] for p in plans["plans"]}["seeker_pro_t1"] == 19900
    r = client.post("/billing/checkout", json={"product": "seeker_pro", "city_id": pune}, headers=seeker)
    assert r.json()["status"] == "paid"
    assert client.get("/me", headers=seeker).json()["entitlements"]["is_pro"] is True
    assert client.post(f"/listings/{ids[3]}/unlock", headers=seeker).status_code == 200

    # Unlocking opened a chat
    convs = client.get("/conversations", headers=seeker).json()
    assert len(convs) == 4
    m = client.post(f"/conversations/{convs[0]['id']}/messages", json={"body": "Is the room still free?"}, headers=seeker)
    assert m.status_code == 201
    owner_view = client.get(f"/conversations/{convs[0]['id']}/messages", headers=owner).json()
    assert owner_view[-1]["body"] == "Is the room still free?" and owner_view[-1]["mine"] is False


def test_spot_counter_closes_listing(client):
    owner = login(client, "9000000020")
    other = login(client, "9000000021")
    blr = city_id(client, "Bengaluru")
    lid = client.post("/listings", json=listing_body(blr, spots_total=2, gender_pref="any"), headers=owner).json()["id"]
    assert client.post(f"/listings/{lid}/fill-spot", headers=other).status_code == 403
    assert client.post(f"/listings/{lid}/fill-spot", headers=owner).json()["spots_free"] == 1
    r = client.post(f"/listings/{lid}/fill-spot", headers=owner).json()
    assert r["spots_free"] == 0 and r["status"] == "filled"
    assert not any(i["id"] == lid for i in client.get("/listings", params={"city_id": blr}).json()["items"])
    # Reopening a spot puts it back live
    assert client.patch(f"/listings/{lid}", json={"spots_free": 1}, headers=owner).json()["status"] == "active"


def test_moderation_holds_broker_and_phone_text(client):
    owner = login(client, "9000000030")
    pune = city_id(client, "Pune")
    r = client.post("/listings", json=listing_body(pune, description="No brokerage, call 98765 43210"), headers=owner)
    assert r.json()["status"] == "pending_review"


def test_boost_and_tier_pricing(client):
    owner = login(client, "9000000040")
    jaipur = city_id(client, "Jaipur")
    lid = client.post("/listings", json=listing_body(jaipur, gender_pref="any"), headers=owner).json()["id"]
    r = client.post("/billing/checkout", json={"product": "flat_boost", "listing_id": lid}, headers=owner)
    assert r.json()["plan"]["id"] == "flat_boost_t2" and r.json()["plan"]["price_paise"] == 14900
    first = client.get("/listings", params={"city_id": jaipur}).json()["items"][0]
    assert first["id"] == lid and first["is_boosted"] is True


def test_alerts_and_reports(client):
    user = login(client, "9000000050")
    indore = city_id(client, "Indore")
    assert client.post("/alerts", json={"city_id": indore, "max_rent": 8000}, headers=user).status_code == 201
    assert client.get("/me/alerts", headers=user).json()[0]["city"] == "Indore"
    owner = login(client, "9000000051")
    lid = client.post("/listings", json=listing_body(indore), headers=owner).json()["id"]
    for n in range(3):
        rep = login(client, f"900000006{n}")
        assert client.post("/reports", json={"listing_id": lid, "reason": "fake"}, headers=rep).status_code == 201
    assert client.get(f"/listings/{lid}", headers=owner).json()["status"] == "pending_review"


def test_jobs_expire_listings(client):
    import psycopg

    from app import jobs
    from app.config import get_settings

    owner = login(client, "9000000070")
    lid = client.post("/listings", json=listing_body(city_id(client, "Pune")), headers=owner).json()["id"]
    with psycopg.connect(get_settings().database_url) as c:
        c.execute("update listings set expires_at = now() - interval '1 minute' where id = %s", (lid,))
    assert jobs.run()["expired"] >= 1
    assert client.get(f"/listings/{lid}", headers=owner).json()["status"] == "expired"

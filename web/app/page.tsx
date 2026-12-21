"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import CityPicker from "@/components/CityPicker";
import ListingCard from "@/components/ListingCard";
import { api, ApiError, City, getToken, Listing, qs } from "@/lib/api";

type Filters = {
  city_id: number | ""; q: string; gender: string; min_spots: string; max_rent: string;
  room_type: string; food: string; sort: string; near: { lat: number; lng: number } | null;
};
const START: Filters = { city_id: "", q: "", gender: "", min_spots: "1", max_rent: "", room_type: "", food: "", sort: "relevant", near: null };

export default function Browse() {
  const [f, setF] = useState<Filters>(START);
  const [city, setCity] = useState<City | null>(null);
  const [data, setData] = useState<{ total: number; items: Listing[]; page: number } | null>(null);
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");
  const [alertMsg, setAlertMsg] = useState("");

  const set = (k: keyof Filters, v: any) => { setPage(1); setF((p) => ({ ...p, [k]: v })); };

  useEffect(() => {
    const t = setTimeout(() => {
      setErr("");
      api(`/listings${qs({
        city_id: f.near ? undefined : f.city_id, q: f.q.trim(), gender: f.gender, min_spots: f.min_spots,
        max_rent: f.max_rent, room_type: f.room_type, food: f.food,
        sort: f.near && f.sort === "relevant" ? "nearest" : f.sort,
        lat: f.near?.lat, lng: f.near?.lng, radius_km: f.near ? 8 : undefined, page,
      })}`)
        .then((d) => setData((prev) => (page > 1 && prev ? { ...d, items: [...prev.items, ...d.items] } : d)))
        .catch((e) => setErr(e.message));
    }, 250);
    return () => clearTimeout(t);
  }, [f, page]);

  function nearMe() {
    if (!navigator.geolocation) return setErr("Location isn't available in this browser");
    navigator.geolocation.getCurrentPosition(
      (p) => set("near", { lat: p.coords.latitude, lng: p.coords.longitude }),
      () => setErr("Allow location access to search near you"),
    );
  }

  async function alertMe() {
    if (!getToken()) { location.href = `/login?next=/`; return; }
    try {
      await api("/alerts", { method: "POST", json: { city_id: f.city_id, gender: f.gender || undefined, max_rent: f.max_rent ? Number(f.max_rent) : undefined } });
      setAlertMsg(`Done. We'll tell you when a vacancy is posted in ${city?.name}.`);
    } catch (e) { setAlertMsg((e as ApiError).message); }
  }

  return (
    <>
      <section className="hero">
        <div className="wrap">
          <h1>Find a spot in a flat that&apos;s already running</h1>
          <p>Flats across India post the beds they need to fill: 1 spot or 2, male, female or anyone. No brokers, no brokerage.</p>
        </div>
      </section>
      <section className="wrap band stack">
        <div className="filters">
          <div><label htmlFor="city">City</label>
            <CityPicker id="city" allowAll value={f.city_id} onChange={(c) => { setCity(c); set("city_id", c?.id ?? ""); set("near", null); }} />
          </div>
          <div><label htmlFor="q">Area or pincode</label>
            <input id="q" value={f.q} placeholder="e.g. Baner or 411045" onChange={(e) => set("q", e.target.value)} />
          </div>
          <div><label htmlFor="gender">I am</label>
            <select id="gender" value={f.gender} onChange={(e) => set("gender", e.target.value)}>
              <option value="">Show all</option><option value="male">Male</option><option value="female">Female</option>
            </select>
          </div>
          <div><label htmlFor="spots">Spots needed</label>
            <select id="spots" value={f.min_spots} onChange={(e) => set("min_spots", e.target.value)}>
              <option value="1">1 or more</option><option value="2">2 or more</option><option value="3">3</option>
            </select>
          </div>
          <div><label htmlFor="rent">Max rent / person</label>
            <select id="rent" value={f.max_rent} onChange={(e) => set("max_rent", e.target.value)}>
              <option value="">No limit</option>
              {[6000, 8000, 10000, 12000, 15000, 20000, 25000].map((r) => <option key={r} value={r}>₹{r.toLocaleString("en-IN")}</option>)}
            </select>
          </div>
          <div><label htmlFor="room">Room</label>
            <select id="room" value={f.room_type} onChange={(e) => set("room_type", e.target.value)}>
              <option value="">Any</option><option value="private">Private</option><option value="sharing">Sharing</option>
            </select>
          </div>
          <div><label htmlFor="food">Food</label>
            <select id="food" value={f.food} onChange={(e) => set("food", e.target.value)}>
              <option value="">Any</option><option value="veg">Veg</option><option value="nonveg_ok">Non-veg OK</option>
            </select>
          </div>
          <div><label htmlFor="sort">Sort</label>
            <select id="sort" value={f.sort} onChange={(e) => set("sort", e.target.value)}>
              <option value="relevant">Recommended</option><option value="newest">Newest</option>
              <option value="rent_low">Rent: low to high</option>{f.near && <option value="nearest">Nearest</option>}
            </select>
          </div>
        </div>
        <div className="row between">
          <span className="muted">
            {data ? `${data.total} vacanc${data.total === 1 ? "y" : "ies"}` : "Loading…"}
            {f.near ? " within 8 km of you" : city ? ` in ${city.name}` : " across India"}
          </span>
          <span className="row">
            {f.near
              ? <button className="btn ghost" onClick={() => set("near", null)}>Clear location</button>
              : <button className="btn ghost" onClick={nearMe}>Near me</button>}
            {(f !== START) && <button className="btn ghost" onClick={() => { setF(START); setCity(null); setPage(1); }}>Reset</button>}
          </span>
        </div>
        {err && <p className="err">{err}</p>}
        {data && data.items.length > 0 && (
          <div className="grid">{data.items.map((l) => <ListingCard key={l.id} l={l} />)}</div>
        )}
        {data && data.items.length < data.total && (
          <button className="btn ghost" onClick={() => setPage((p) => p + 1)}>Show more</button>
        )}
        {data && data.total === 0 && (
          <div className="empty stack">
            <h3>No vacancies match yet{city ? ` in ${city.name}` : ""}</h3>
            <p className="muted">Try a higher rent or fewer filters.{city && " Or get a message the moment a flat posts here."}</p>
            {city && <div><button className="btn" onClick={alertMe}>Alert me for {city.name}</button></div>}
            {alertMsg && <p className="ok">{alertMsg}</p>}
            <p className="small muted">Have a spare bed? <Link href="/post">Post a vacancy for free</Link>.</p>
          </div>
        )}
      </section>
    </>
  );
}

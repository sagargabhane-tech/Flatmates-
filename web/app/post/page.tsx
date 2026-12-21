"use client";
import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import CityPicker from "@/components/CityPicker";
import { api, City, getToken, Listing } from "@/lib/api";
import { AMENITIES, FLAT_TYPES } from "@/lib/labels";

type Form = {
  locality: string; pincode: string; flat_type: string; spots_total: string; gender_pref: string; room_type: string;
  rent_per_person: string; deposit: string; available_from: string; occupation_pref: string; food_pref: string;
  amenities: string[]; description: string; contact_name: string; contact_phone: string;
};
const EMPTY: Form = {
  locality: "", pincode: "", flat_type: "2BHK", spots_total: "1", gender_pref: "any", room_type: "private",
  rent_per_person: "", deposit: "", available_from: "", occupation_pref: "any", food_pref: "any",
  amenities: [], description: "", contact_name: "", contact_phone: "",
};

function Seg({ name, value, onChange, options }: { name: string; value: string; onChange: (v: string) => void; options: [string, string][] }) {
  return (
    <div className="seg">
      {options.map(([v, label]) => (
        <span key={v}>
          <input type="radio" id={`${name}-${v}`} name={name} value={v} checked={value === v} onChange={() => onChange(v)} />
          <label htmlFor={`${name}-${v}`}>{label}</label>
        </span>
      ))}
    </div>
  );
}

export default function Post() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [city, setCity] = useState<City | null>(null);
  const [f, setF] = useState<Form>(EMPTY);
  const [pin, setPin] = useState<{ lat: number; lng: number } | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Listing | null>(null);

  useEffect(() => {
    setAuthed(!!getToken());
    try { const d = localStorage.getItem("ff_post_draft"); if (d) setF({ ...EMPTY, ...JSON.parse(d) }); } catch {}
  }, []);
  useEffect(() => { try { localStorage.setItem("ff_post_draft", JSON.stringify(f)); } catch {} }, [f]);

  const set = (k: keyof Form, v: any) => setF((p) => ({ ...p, [k]: v }));
  const toggle = (a: string) => set("amenities", f.amenities.includes(a) ? f.amenities.filter((x) => x !== a) : [...f.amenities, a]);

  function useLocation() {
    navigator.geolocation?.getCurrentPosition(
      (p) => setPin({ lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6) }),
      () => setErr("Couldn't read your location. The city centre will be used instead."),
    );
  }

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr("");
    if (!city) return setErr("Choose a city");
    setBusy(true);
    try {
      const listing = await api<Listing>("/listings", {
        method: "POST",
        json: {
          city_id: city.id, locality: f.locality, pincode: f.pincode || null, lat: pin?.lat, lng: pin?.lng,
          flat_type: f.flat_type, spots_total: Number(f.spots_total), gender_pref: f.gender_pref, room_type: f.room_type,
          rent_per_person: Number(f.rent_per_person), deposit: f.deposit ? Number(f.deposit) : null,
          available_from: f.available_from || null, occupation_pref: f.occupation_pref, food_pref: f.food_pref,
          amenities: f.amenities, description: f.description || null, contact_name: f.contact_name, contact_phone: f.contact_phone,
        },
      });
      for (const file of files.slice(0, 6)) {
        const fd = new FormData(); fd.append("file", file);
        await api(`/listings/${listing.id}/photos`, { method: "POST", body: fd }).catch(() => null);
      }
      try { localStorage.removeItem("ff_post_draft"); } catch {}
      setF(EMPTY); setFiles([]); setDone(listing);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  if (authed === false) {
    return (
      <section className="wrap band stack" style={{ maxWidth: 560 }}>
        <h2 style={{ fontSize: 30 }}>Post a vacancy in your flat</h2>
        <p className="muted">Posting is free. Log in with your phone first so seekers know you&apos;re real.</p>
        <div><Link className="btn" href="/login?next=/post">Log in to post</Link></div>
      </section>
    );
  }
  if (done) {
    return (
      <section className="wrap band stack" style={{ maxWidth: 560 }}>
        <h2 style={{ fontSize: 30 }}>{done.status === "active" ? "Your vacancy is live" : "Thanks, we're checking your listing"}</h2>
        <p className="muted">
          {done.status === "active"
            ? "Seekers can find it now. When a spot is filled, mark it in My listings and the count updates."
            : "Something in the description needs a quick check (phone numbers, links or broker terms). It usually goes live within a few hours."}
        </p>
        <div className="row"><Link className="btn" href={`/listings/${done.id}`}>View listing</Link><Link className="btn ghost" href="/me">My listings</Link></div>
      </section>
    );
  }

  return (
    <section className="wrap band">
      <h2 style={{ fontSize: 30, marginBottom: 6 }}>Post a vacancy in your flat</h2>
      <p className="muted" style={{ marginTop: 0, marginBottom: 18 }}>Takes about a minute. Your number stays hidden until a seeker unlocks it.</p>
      <form className="formgrid" style={{ maxWidth: 900 }} onSubmit={submit}>
        <div><label htmlFor="city">City</label><CityPicker id="city" required value={city?.id ?? ""} onChange={setCity} /></div>
        <div><label htmlFor="locality">Locality or society</label><input id="locality" required minLength={2} maxLength={120} placeholder="e.g. Baner, Sai Nagar" value={f.locality} onChange={(e) => set("locality", e.target.value)} /></div>
        <div><label htmlFor="pincode">Pincode</label><input id="pincode" inputMode="numeric" pattern="[1-9][0-9]{5}" maxLength={6} placeholder="411045" value={f.pincode} onChange={(e) => set("pincode", e.target.value)} /></div>
        <div>
          <label>Exact location</label>
          <div className="row">
            <button type="button" className="btn ghost" onClick={useLocation}>{pin ? "Location added ✓" : "Use my current location"}</button>
            <span className="small muted">Helps “near me” search. Optional.</span>
          </div>
        </div>
        <div><label htmlFor="flat_type">Flat type</label>
          <select id="flat_type" value={f.flat_type} onChange={(e) => set("flat_type", e.target.value)}>{FLAT_TYPES.map((t) => <option key={t} value={t}>{t.replace("BHK", " BHK")}</option>)}</select>
        </div>
        <div><label htmlFor="rent">Rent per person (₹ / month)</label><input id="rent" type="number" inputMode="numeric" min={500} required placeholder="11000" value={f.rent_per_person} onChange={(e) => set("rent_per_person", e.target.value)} /></div>
        <fieldset className="full"><legend>How many spots are free?</legend>
          <Seg name="spots" value={f.spots_total} onChange={(v) => set("spots_total", v)} options={[["1", "1 person"], ["2", "2 people"], ["3", "3 people"]]} />
        </fieldset>
        <fieldset><legend>Who can apply?</legend>
          <Seg name="gender" value={f.gender_pref} onChange={(v) => set("gender_pref", v)} options={[["male", "Male"], ["female", "Female"], ["any", "Anyone"]]} />
        </fieldset>
        <fieldset><legend>Room</legend>
          <Seg name="room" value={f.room_type} onChange={(v) => set("room_type", v)} options={[["private", "Private"], ["sharing", "Sharing"]]} />
        </fieldset>
        <div><label htmlFor="deposit">Deposit (₹)</label><input id="deposit" type="number" inputMode="numeric" min={0} placeholder="25000" value={f.deposit} onChange={(e) => set("deposit", e.target.value)} /></div>
        <div><label htmlFor="date">Available from</label><input id="date" type="date" value={f.available_from} onChange={(e) => set("available_from", e.target.value)} /></div>
        <div><label htmlFor="occ">Preferred</label>
          <select id="occ" value={f.occupation_pref} onChange={(e) => set("occupation_pref", e.target.value)}>
            <option value="any">Anyone</option><option value="working">Working professional</option><option value="student">Student</option>
          </select>
        </div>
        <div><label htmlFor="food">Food</label>
          <select id="food" value={f.food_pref} onChange={(e) => set("food_pref", e.target.value)}>
            <option value="any">Any</option><option value="veg">Veg only</option><option value="nonveg_ok">Non-veg OK</option>
          </select>
        </div>
        <fieldset className="full"><legend>Amenities</legend>
          <div className="seg">
            {Object.entries(AMENITIES).map(([k, v]) => (
              <span key={k}><input type="checkbox" id={`am-${k}`} checked={f.amenities.includes(k)} onChange={() => toggle(k)} /><label htmlFor={`am-${k}`}>{v}</label></span>
            ))}
          </div>
        </fieldset>
        <div className="full"><label htmlFor="desc">About the flat and flatmates</label>
          <textarea id="desc" maxLength={1500} placeholder="2 working guys, quiet flat, 10 minutes from the IT park…" value={f.description} onChange={(e) => set("description", e.target.value)} />
          <span className="small muted">Don&apos;t put phone numbers or links here; seekers unlock your number.</span>
        </div>
        <div className="full"><label htmlFor="photos">Photos (up to 6, JPG or PNG, under 5 MB each)</label>
          <input id="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => setFiles(Array.from(e.target.files ?? []).slice(0, 6))} />
        </div>
        <div><label htmlFor="cname">Your name</label><input id="cname" required minLength={2} autoComplete="name" value={f.contact_name} onChange={(e) => set("contact_name", e.target.value)} /></div>
        <div><label htmlFor="cphone">Phone for seekers</label><input id="cphone" type="tel" inputMode="tel" required placeholder="98xxx xxxxx" value={f.contact_phone} onChange={(e) => set("contact_phone", e.target.value)} /></div>
        <div className="full row">
          <button className="btn" disabled={busy}>{busy ? "Publishing…" : "Publish vacancy"}</button>
          {err && <span className="err">{err}</span>}
        </div>
      </form>
    </section>
  );
}

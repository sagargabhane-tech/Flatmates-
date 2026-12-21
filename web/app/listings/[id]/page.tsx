"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, getToken, Listing, Plan, pay, paise, qs, rupees } from "@/lib/api";
import { AMENITIES, ago, fmtDate, FOOD, GENDER, OCC, ROOM } from "@/lib/labels";

export default function ListingPage({ params }: { params: { id: string } }) {
  const [l, setL] = useState<Listing | null>(null);
  const [err, setErr] = useState("");
  const [upgrade, setUpgrade] = useState<Plan[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState(false);
  const [note, setNote] = useState("");

  const load = () => api<Listing>(`/listings/${params.id}`).then(setL).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, [params.id]);

  async function unlock() {
    if (!getToken()) { location.href = `/login?next=/listings/${params.id}`; return; }
    setBusy(true); setErr("");
    try {
      setL(await api<Listing>(`/listings/${params.id}/unlock`, { method: "POST" }));
    } catch (e) {
      const ae = e as ApiError;
      if (ae.status === 402 && l) {
        const r = await api(`/plans${qs({ city_id: l.city_id })}`);
        setUpgrade(r.plans.filter((p: Plan) => p.kind !== "boost"));
      } else setErr(ae.message);
    } finally { setBusy(false); }
  }

  async function buy(p: Plan) {
    setBusy(true);
    try {
      const done = await pay(p.kind === "subscription" ? "seeker_pro" : "unlock", { city_id: l!.city_id, listing_id: l!.id });
      if (done) {
        setUpgrade(null);
        window.dispatchEvent(new Event("ff-auth"));
        if (p.kind === "subscription") await unlock(); else await load();
      }
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  async function sendReport(reason: string) {
    try { await api("/reports", { method: "POST", json: { listing_id: params.id, reason } }); setNote("Thanks. Our team will review this listing."); }
    catch (e: any) { setNote(e.message); }
    setReport(false);
  }

  if (err && !l) return <section className="wrap band"><p className="err">{err}</p><Link href="/">Back to search</Link></section>;
  if (!l) return <section className="wrap band muted">Loading…</section>;

  return (
    <section className="wrap band" style={{ maxWidth: 860 }}>
      <p className="small"><Link href="/">← All vacancies</Link></p>
      {l.photos.length > 0 && (
        <div className="grid" style={{ marginBottom: 16 }}>
          {l.photos.map((p) => <img key={p} className="thumb" src={p} alt={`Photo of the flat in ${l.locality}`} />)}
        </div>
      )}
      <div className="row between" style={{ alignItems: "start" }}>
        <div>
          <h1 style={{ fontSize: "clamp(28px,4vw,40px)" }}>{l.flat_type.replace("BHK", " BHK")} in {l.locality}</h1>
          <p className="muted" style={{ margin: "6px 0 0" }}>{l.city}, {l.state}{l.pincode ? ` · ${l.pincode}` : ""} · posted {ago(l.created_at)}</p>
        </div>
        <div className="spots"><b>{l.spots_free}</b><small>of {l.spots_total} spot{l.spots_total > 1 ? "s" : ""} free</small></div>
      </div>

      <div className="rent" style={{ margin: "16px 0" }}>
        {rupees(l.rent_per_person)} <small>per person / month{l.deposit ? ` · deposit ${rupees(l.deposit)}` : ""}</small>
      </div>
      <div className="chips">
        <span className="chip dark">{GENDER[l.gender_pref]}</span>
        <span className="chip">{ROOM[l.room_type]}</span>
        <span className="chip">{OCC[l.occupation_pref]}</span>
        <span className="chip">{FOOD[l.food_pref]}</span>
        <span className="chip">Move in: {fmtDate(l.available_from)}</span>
      </div>
      {l.amenities.length > 0 && (
        <>
          <h3 style={{ marginTop: 22, marginBottom: 8 }}>Amenities</h3>
          <div className="chips">{l.amenities.map((a) => <span key={a} className="chip">{AMENITIES[a] ?? a}</span>)}</div>
        </>
      )}
      {l.description && (
        <>
          <h3 style={{ marginTop: 22, marginBottom: 8 }}>About the flat</h3>
          <p style={{ whiteSpace: "pre-line", marginTop: 0 }}>{l.description}</p>
        </>
      )}

      <div className="panel stack" style={{ marginTop: 22 }}>
        {l.is_owner ? (
          <p style={{ margin: 0 }}>This is your listing. <Link href="/me">Manage it</Link>.</p>
        ) : l.contact_unlocked ? (
          <>
            <div><strong>{l.contact_name}</strong></div>
            <div className="row">
              <a className="btn" href={`tel:${l.contact_phone}`}>Call {l.contact_phone}</a>
              <a className="btn ghost" href={`https://wa.me/${l.contact_phone?.replace("+", "")}`} target="_blank" rel="noreferrer">WhatsApp</a>
              <Link className="btn ghost" href="/chat">Chat in app</Link>
            </div>
            <p className="small muted" style={{ margin: 0 }}>Never pay a deposit before you have visited the flat and met the flatmates.</p>
          </>
        ) : (
          <>
            <div><strong>{l.contact_name}</strong> <span className="muted">· phone hidden</span></div>
            <div><button className="btn" onClick={unlock} disabled={busy}>View contact</button></div>
            <p className="small muted" style={{ margin: 0 }}>Free plan includes 3 contacts a month.</p>
          </>
        )}
        {err && <p className="err" style={{ margin: 0 }}>{err}</p>}
      </div>

      {!l.is_owner && (
        <p className="small" style={{ marginTop: 16 }}>
          {note ? <span className="ok">{note}</span> : report ? (
            <span className="row">
              Why?{" "}
              {[["fake", "Looks fake"], ["broker", "It's a broker"], ["already_filled", "Already filled"], ["wrong_info", "Wrong details"]].map(([k, v]) => (
                <button key={k} className="btn ghost" onClick={() => getToken() ? sendReport(k) : (location.href = `/login?next=/listings/${l.id}`)}>{v}</button>
              ))}
            </span>
          ) : <button className="btn ghost" onClick={() => setReport(true)}>Report this listing</button>}
        </p>
      )}

      {upgrade && (
        <div className="scrim" role="dialog" aria-modal="true" aria-labelledby="up-title" onClick={(e) => e.target === e.currentTarget && setUpgrade(null)}>
          <div className="modal">
            <h3 id="up-title" style={{ fontSize: 24 }}>You&apos;ve used your free contacts this month</h3>
            <p className="muted" style={{ margin: 0 }}>Pick one to see {l.contact_name}&apos;s number now.</p>
            {upgrade.map((p) => (
              <button key={p.id} className={p.kind === "subscription" ? "btn" : "btn ghost"} disabled={busy} onClick={() => buy(p)}>
                {p.kind === "subscription" ? `Seeker Pro: unlimited contacts, ${paise(p.price_paise)} / month` : `Just this one: ${paise(p.price_paise)}`}
              </button>
            ))}
            <button className="btn ghost" onClick={() => setUpgrade(null)}>Maybe later</button>
          </div>
        </div>
      )}
    </section>
  );
}

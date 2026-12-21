"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useMe } from "@/components/Header";
import { api, getToken, Listing, pay, rupees } from "@/lib/api";
import { GENDER } from "@/lib/labels";

type Alert = { id: string; city: string; filters: { max_rent?: number; gender?: string } };
const STATUS: Record<string, string> = { active: "Live", filled: "Filled", expired: "Expired", pending_review: "Being checked" };

export default function MyListings() {
  const me = useMe();
  const [items, setItems] = useState<Listing[] | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [msg, setMsg] = useState("");

  const load = () => {
    api<Listing[]>("/me/listings").then(setItems).catch((e) => setMsg(e.message));
    api<Alert[]>("/me/alerts").then(setAlerts).catch(() => {});
  };
  useEffect(() => { if (!getToken()) location.href = "/login?next=/me"; else load(); }, []);

  async function act(fn: () => Promise<unknown>, ok: string) {
    setMsg("");
    try { await fn(); setMsg(ok); load(); } catch (e: any) { setMsg(e.message); }
  }

  return (
    <section className="wrap band stack">
      <div className="row between">
        <h2 style={{ fontSize: 30 }}>My listings</h2>
        <Link className="btn" href="/post">Post a vacancy</Link>
      </div>
      {me && (
        <p className="muted" style={{ margin: 0 }}>
          {me.phone} ·{" "}
          {me.entitlements.is_pro ? "Seeker Pro: unlimited contacts" : `${me.entitlements.free_unlocks_left} of ${me.entitlements.free_unlocks_limit} free contacts left this month`}
        </p>
      )}
      {msg && <p className="ok">{msg}</p>}
      {items && items.length === 0 && (
        <div className="empty stack"><h3>No vacancies yet</h3><p className="muted">Have a spare bed? Posting is free.</p></div>
      )}
      <div className="stack">
        {items?.map((l) => (
          <div key={l.id} className={`card${l.is_boosted ? " boost" : ""}`}>
            <div className="head">
              <div>
                <h3><Link href={`/listings/${l.id}`}>{l.flat_type.replace("BHK", " BHK")} · {l.locality}, {l.city}</Link></h3>
                <div className="muted small">
                  {STATUS[l.status] ?? l.status} · {rupees(l.rent_per_person)} / person · {GENDER[l.gender_pref]} · {l.views} views · {l.unlocks ?? 0} contacts shared
                  {l.status === "active" && ` · expires ${new Date(l.expires_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`}
                </div>
              </div>
              <div className="spots"><b>{l.spots_free}</b><small>of {l.spots_total} free</small></div>
            </div>
            <div className="row">
              {l.spots_free > 0 && l.status === "active" && (
                <button className="btn dark" onClick={() => act(() => api(`/listings/${l.id}/fill-spot`, { method: "POST" }), l.spots_free === 1 ? "All spots filled. Listing closed." : "One spot marked as filled.")}>
                  A spot got filled
                </button>
              )}
              {l.status === "filled" && (
                <button className="btn ghost" onClick={() => act(() => api(`/listings/${l.id}`, { method: "PATCH", json: { spots_free: 1 } }), "Listing reopened with 1 spot.")}>Reopen a spot</button>
              )}
              {(l.status === "active" || l.status === "expired") && (
                <button className="btn ghost" onClick={() => act(() => api(`/listings/${l.id}/renew`, { method: "POST" }), "Renewed for 30 days.")}>Renew 30 days</button>
              )}
              {l.status === "active" && !l.is_boosted && (
                <button className="btn ghost" onClick={() => act(async () => { if (!(await pay("flat_boost", { listing_id: l.id }))) throw new Error("Payment cancelled"); }, "Boosted: your listing is at the top for 15 days.")}>Boost to top</button>
              )}
              <button className="btn ghost" onClick={() => confirmDelete(l) && act(() => api(`/listings/${l.id}`, { method: "DELETE" }), "Listing removed.")}>Remove</button>
            </div>
          </div>
        ))}
      </div>

      {alerts.length > 0 && (
        <>
          <h3 style={{ marginTop: 16 }}>My alerts</h3>
          <div className="stack">
            {alerts.map((a) => (
              <div key={a.id} className="row between panel">
                <span>New vacancies in <strong>{a.city}</strong>{a.filters.max_rent ? ` under ${rupees(a.filters.max_rent)}` : ""}</span>
                <button className="btn ghost" onClick={() => act(() => api(`/alerts/${a.id}`, { method: "DELETE" }), "Alert removed.")}>Stop</button>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function confirmDelete(l: Listing) {
  return window.confirm(`Remove the listing in ${l.locality}? Seekers will no longer see it.`);
}

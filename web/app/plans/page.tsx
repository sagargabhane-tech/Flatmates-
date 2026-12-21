"use client";
import { useEffect, useState } from "react";
import CityPicker from "@/components/CityPicker";
import { useMe } from "@/components/Header";
import { api, City, getToken, Plan, pay, paise, qs } from "@/lib/api";

const FEATURES: Record<string, string[]> = {
  free: ["Post unlimited vacancies", "Browse every listing", "3 contact unlocks a month"],
  subscription: ["Unlimited contact unlocks", "In-app chat with flats", "Alerts for new matching vacancies"],
  boost: ["Your listing pinned at the top of its city", "Shown first to Pro seekers", "Buy from My listings"],
};

export default function Plans() {
  const me = useMe();
  const [city, setCity] = useState<City | null>(null);
  const [data, setData] = useState<{ tier: number; plans: Plan[] } | null>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api(`/plans${qs({ city_id: city?.id })}`).then(setData); }, [city]);
  const sub = data?.plans.find((p) => p.kind === "subscription");
  const boost = data?.plans.find((p) => p.kind === "boost");

  async function buyPro() {
    if (!getToken()) { location.href = "/login?next=/plans"; return; }
    setBusy(true); setMsg("");
    try {
      if (await pay("seeker_pro", { city_id: city?.id })) { setMsg("Seeker Pro is active. Enjoy unlimited contacts."); window.dispatchEvent(new Event("ff-auth")); }
    } catch (e: any) { setMsg(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="wrap band stack">
      <div>
        <h2 style={{ fontSize: 30, marginBottom: 6 }}>Simple plans for seekers and flats</h2>
        <p className="muted" style={{ margin: 0 }}>Posting is always free. Prices depend on the city you&apos;re searching in.</p>
      </div>
      <div style={{ maxWidth: 320 }}><label htmlFor="pcity">Show prices for</label><CityPicker id="pcity" value={city?.id ?? ""} onChange={setCity} /></div>
      {me?.entitlements.is_pro && <p className="ok">You have Seeker Pro until {new Date(me.entitlements.pro_until!).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}.</p>}
      <div className="plans">
        <div className="plan">
          <span className="small muted">Everyone</span><h3>Free</h3><div className="price">₹0</div>
          <ul>{FEATURES.free.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
        {sub && (
          <div className="plan hot">
            <span className="small" style={{ color: "var(--coral)", fontWeight: 600 }}>Looking for a room</span><h3>Seeker Pro</h3>
            <div className="price">{paise(sub.price_paise)} <small>/ {sub.period_days} days</small></div>
            <ul>{FEATURES.subscription.map((x) => <li key={x}>{x}</li>)}</ul>
            <button className="btn" disabled={busy} onClick={buyPro}>{me?.entitlements.is_pro ? "Add 30 more days" : "Get Seeker Pro"}</button>
          </div>
        )}
        {boost && (
          <div className="plan">
            <span className="small muted">Filling a vacancy</span><h3>Flat Boost</h3>
            <div className="price">{paise(boost.price_paise)} <small>/ listing, {boost.period_days} days</small></div>
            <ul>{FEATURES.boost.map((x) => <li key={x}>{x}</li>)}</ul>
            <a className="btn ghost" href="/me">Boost a listing</a>
          </div>
        )}
      </div>
      {msg && <p className={msg.includes("active") ? "ok" : "err"}>{msg}</p>}
      <p className="small muted">Payments by Razorpay: UPI, cards and netbanking. Seeker Pro doesn&apos;t renew automatically.</p>
    </section>
  );
}

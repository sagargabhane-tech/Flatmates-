"use client";
import { FormEvent, useState } from "react";
import { api, getParam, setToken } from "@/lib/api";

export default function Login() {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"phone" | "code">("phone");
  const [hint, setHint] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function send(e: FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = await api("/auth/otp/request", { method: "POST", json: { phone } });
      setHint(r.dev_hint || ""); setStep("code");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  async function verify(e: FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = await api("/auth/otp/verify", { method: "POST", json: { phone, code } });
      setToken(r.token);
      const next = getParam("next");
      location.href = next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="wrap band" style={{ maxWidth: 460 }}>
      <h2 style={{ fontSize: 30, marginBottom: 6 }}>Log in with your phone</h2>
      <p className="muted" style={{ marginTop: 0 }}>We&apos;ll text you a 6-digit code. No password needed.</p>
      {step === "phone" ? (
        <form onSubmit={send} className="stack">
          <div>
            <label htmlFor="phone">Mobile number</label>
            <input id="phone" type="tel" inputMode="tel" autoComplete="tel" placeholder="98xxx xxxxx" value={phone} onChange={(e) => setPhone(e.target.value)} required />
          </div>
          <button className="btn" disabled={busy}>Send code</button>
        </form>
      ) : (
        <form onSubmit={verify} className="stack">
          <div>
            <label htmlFor="code">Code sent to {phone}</label>
            <input id="code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} required />
          </div>
          {hint && <p className="small muted">{hint}</p>}
          <button className="btn" disabled={busy}>Verify and continue</button>
          <button type="button" className="btn ghost" onClick={() => setStep("phone")}>Change number</button>
        </form>
      )}
      {err && <p className="err">{err}</p>}
    </section>
  );
}

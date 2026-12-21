"use client";
import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";
import { api, getToken } from "@/lib/api";

type Msg = { id: number; body: string; created_at: string; mine: boolean };

export default function Thread({ params }: { params: { id: string } }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [err, setErr] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const last = useRef(0);

  useEffect(() => {
    if (!getToken()) { location.href = `/login?next=/chat/${params.id}`; return; }
    const poll = () =>
      api<Msg[]>(`/conversations/${params.id}/messages?after=${last.current}`)
        .then((m) => { if (m.length) { last.current = m[m.length - 1].id; setMsgs((p) => [...p, ...m]); } })
        .catch((e) => setErr(e.message));
    poll();
    const t = setInterval(poll, 4000); // Phase 2: replace polling with WebSockets or FCM
    return () => clearInterval(t);
  }, [params.id]);

  useEffect(() => { box.current?.scrollTo({ top: box.current.scrollHeight }); }, [msgs]);

  async function send(e: FormEvent) {
    e.preventDefault();
    const body = text.trim();
    if (!body) return;
    setText("");
    try {
      const m = await api(`/conversations/${params.id}/messages`, { method: "POST", json: { body } });
      last.current = m.id;
      setMsgs((p) => [...p, { ...m, mine: true }]);
    } catch (e: any) { setErr(e.message); setText(body); }
  }

  return (
    <section className="wrap band stack" style={{ maxWidth: 720 }}>
      <p className="small" style={{ margin: 0 }}><Link href="/chat">← All chats</Link></p>
      <div className="msgs" ref={box} aria-live="polite">
        {msgs.length === 0 && <p className="muted small">Ask about the flatmates, rules and when you can visit.</p>}
        {msgs.map((m) => <div key={m.id} className={`msg${m.mine ? " mine" : ""}`}>{m.body}</div>)}
      </div>
      <form className="row" onSubmit={send}>
        <input aria-label="Message" value={text} maxLength={2000} placeholder="Type a message" onChange={(e) => setText(e.target.value)} style={{ flex: 1 }} />
        <button className="btn">Send</button>
      </form>
      {err && <p className="err">{err}</p>}
    </section>
  );
}

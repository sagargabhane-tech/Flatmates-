"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import { ago } from "@/lib/labels";

type Conv = { id: string; listing_id: string; locality: string; city: string; flat_type: string; other_name: string; last_message: string | null; last_at: string | null };

export default function Chats() {
  const [items, setItems] = useState<Conv[] | null>(null);
  useEffect(() => {
    if (!getToken()) { location.href = "/login?next=/chat"; return; }
    api<Conv[]>("/conversations").then(setItems);
  }, []);
  return (
    <section className="wrap band stack" style={{ maxWidth: 720 }}>
      <h2 style={{ fontSize: 30 }}>Chats</h2>
      {items?.length === 0 && <div className="empty"><p className="muted">Unlock a vacancy&apos;s contact to start a chat with the flat.</p></div>}
      <div className="list stack">
        {items?.map((c) => (
          <Link key={c.id} href={`/chat/${c.id}`}>
            <div className="row between"><strong>{c.other_name}</strong>{c.last_at && <span className="small muted">{ago(c.last_at)}</span>}</div>
            <div className="small muted">{c.flat_type.replace("BHK", " BHK")} · {c.locality}, {c.city}</div>
            <div className="small">{c.last_message ?? "No messages yet. Say hello."}</div>
          </Link>
        ))}
      </div>
    </section>
  );
}

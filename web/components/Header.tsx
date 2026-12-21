"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getToken, Me, setToken } from "@/lib/api";

export function useMe() {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  useEffect(() => {
    const load = () => {
      if (!getToken()) return setMe(null);
      api<Me>("/me").then(setMe).catch(() => setMe(null));
    };
    load();
    window.addEventListener("ff-auth", load);
    return () => window.removeEventListener("ff-auth", load);
  }, []);
  return me;
}

export default function Header() {
  const path = usePathname();
  const me = useMe();
  const links = [
    ["/", "Find a room"],
    ["/post", "Post a vacancy"],
    ["/plans", "Plans"],
    ...(me ? [["/me", "My listings"], ["/chat", "Chats"]] : []),
  ];
  return (
    <header className="top">
      <div className="wrap">
        <Link href="/" className="logo" aria-label="Flatmate Finder home">
          <svg width="32" height="32" viewBox="0 0 34 34" aria-hidden="true">
            <path d="M4 16 17 5l13 11v14H4z" fill="var(--coral)" />
            <rect x="10" y="19" width="6" height="11" fill="var(--sun)" />
            <rect x="19" y="18" width="6" height="5" fill="var(--sun)" />
          </svg>
          Flatmate Finder
        </Link>
        <nav className="nav" aria-label="Main">
          {links.map(([href, label]) => (
            <Link key={href} href={href} className={path === href || (href !== "/" && path.startsWith(href)) ? "on" : ""}>
              {label}
            </Link>
          ))}
        </nav>
        {me === undefined ? null : me ? (
          <span className="row">
            <Link href="/plans" className="pill">{me.entitlements.is_pro ? "Seeker Pro" : "Free plan"}</Link>
            <button className="btn ghost" onClick={() => { setToken(null); location.href = "/"; }}>Log out</button>
          </span>
        ) : (
          <Link href={`/login?next=${encodeURIComponent(path)}`} className="btn dark">Log in</Link>
        )}
      </div>
    </header>
  );
}

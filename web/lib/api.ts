export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN_KEY = "ff_token";

export type City = {
  id: number; name: string; state: string; tier: number; is_focus: boolean;
  lat: number | null; lng: number | null; active_listings: number;
};

export type Listing = {
  id: string; city_id: number; city: string; state: string; tier: number;
  locality: string; pincode: string | null; lat: number | null; lng: number | null;
  flat_type: string; spots_total: number; spots_free: number;
  gender_pref: "male" | "female" | "any"; room_type: "private" | "sharing";
  rent_per_person: number; deposit: number | null; available_from: string | null;
  occupation_pref: "working" | "student" | "any"; food_pref: "any" | "veg" | "nonveg_ok";
  amenities: string[]; description: string | null; contact_name: string; contact_phone: string | null;
  status: string; is_boosted: boolean; views: number; expires_at: string; created_at: string;
  photos: string[]; is_owner: boolean; contact_unlocked: boolean; distance_m?: number | null; unlocks?: number;
};

export type Entitlements = {
  is_pro: boolean; pro_until: string | null; free_unlocks_used: number;
  free_unlocks_limit: number; free_unlocks_left: number | null;
};

export type Me = { id: string; phone: string; name: string | null; gender: string | null; is_admin: boolean; entitlements: Entitlements };

export type Plan = { id: string; kind: "subscription" | "boost" | "unlock"; tier: number; name: string; price_paise: number; period_days: number };

export class ApiError extends Error {
  constructor(public status: number, message: string, public detail?: unknown) { super(message); }
}

export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(t: string | null) {
  try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch {}
  window.dispatchEvent(new Event("ff-auth"));
}

export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = opts.body;
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
  const res = await fetch(`${API_URL}${path}`, { ...opts, headers, body });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token) setToken(null);
    const d = data?.detail;
    const msg = typeof d === "string" ? d : Array.isArray(d) ? d.map((e: any) => e.msg?.replace(/^Value error, /, "")).join(". ") : d?.message || "Something went wrong";
    throw new ApiError(res.status, msg, d);
  }
  return data as T;
}

export const rupees = (n: number) => "₹" + n.toLocaleString("en-IN");
export const paise = (p: number) => rupees(Math.round(p / 100));

export function qs(params: Record<string, string | number | undefined | null | boolean>) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "" && v !== false) u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : "";
}

export function getParam(name: string): string | null {
  if (typeof window === "undefined") return null;
  return new URLSearchParams(window.location.search).get(name);
}

/** Opens Razorpay Checkout for an order created by /billing/checkout, or returns at once in mock mode. */
export async function pay(product: "seeker_pro" | "flat_boost" | "unlock", opts: { city_id?: number; listing_id?: string } = {}) {
  const order = await api("/billing/checkout", { method: "POST", json: { product, ...opts } });
  if (order.mode === "mock") return true;
  await new Promise<void>((resolve, reject) => {
    if ((window as any).Razorpay) return resolve();
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Could not load payment window"));
    document.body.appendChild(s);
  });
  return new Promise<boolean>((resolve, reject) => {
    const rzp = new (window as any).Razorpay({
      key: order.key_id, order_id: order.order_id, amount: order.amount, currency: order.currency,
      name: order.name, description: order.description, prefill: order.prefill, theme: { color: "#e8442e" },
      handler: async (resp: any) => {
        try { await api("/billing/verify", { method: "POST", json: resp }); resolve(true); } catch (e) { reject(e); }
      },
      modal: { ondismiss: () => resolve(false) },
    });
    rzp.open();
  });
}

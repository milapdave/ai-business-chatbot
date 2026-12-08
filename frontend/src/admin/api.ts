const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
const TOKEN_KEY = "admin.token";

export const session = {
  get token() {
    return localStorage.getItem(TOKEN_KEY);
  },
  set(token: string) {
    localStorage.setItem(TOKEN_KEY, token);
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
  },
};

export class AdminError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

/** Called when the server says the session is gone; AdminApp sets this to show the login page. */
export let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

export async function adminFetch<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api/admin${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(session.token ? { Authorization: `Bearer ${session.token}` } : {}),
        ...(init.headers || {}),
      },
    });
  } catch {
    throw new AdminError("Can't reach the server.", 0);
  }
  if (res.status === 401 && path !== "/login") {
    session.clear();
    onUnauthorized();
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail))
        msg = body.detail.map((d: any) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
    } catch {
      /* ignore */
    }
    throw new AdminError(msg, res.status);
  }
  return res.json();
}

export const get = <T = any>(path: string) => adminFetch<T>(path);
export const send = <T = any>(method: "POST" | "PUT" | "PATCH", path: string, body?: unknown) =>
  adminFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

// ------------------------------------------------------------------ shared types

export type Customer = { id: number; name: string; email: string; phone: string };
export type Booking = {
  id: number;
  reference: string;
  service: string;
  service_id: number;
  start: string;
  end: string;
  date: string;
  time: string;
  duration_minutes: number;
  status: "confirmed" | "completed" | "no_show" | "cancelled";
  price: string;
  notes: string;
  customer: Customer;
  created_at: string;
};
export type OrderItem = { sku: string; name: string; quantity: number; unit_price: string };
export type Order = {
  id: number;
  reference: string;
  status: "confirmed" | "ready" | "shipped" | "completed" | "cancelled";
  fulfillment: "pickup" | "delivery";
  address: string;
  items: OrderItem[];
  total: string;
  placed_at: string;
  customer: Customer;
};
export type Alert = { id: number; kind: string; title: string; body: string; link: string; read: boolean; at: string };

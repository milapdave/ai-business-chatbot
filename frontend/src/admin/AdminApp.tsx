import { useCallback, useEffect, useRef, useState } from "react";
import "./admin.css";
import { Alert, get, send, session, setUnauthorizedHandler } from "./api";
import { Bookings } from "./Bookings";
import { Catalog } from "./Catalog";
import { Chats } from "./Chats";
import { Customers } from "./Customers";
import { Dashboard } from "./Dashboard";
import { Login } from "./Login";
import { Orders } from "./Orders";
import { SettingsPage } from "./Settings";

const NAV = [
  ["", "Dashboard", "◧"],
  ["bookings", "Bookings", "📅"],
  ["orders", "Orders", "🛍"],
  ["customers", "Customers", "👥"],
  ["chats", "Chats", "💬"],
  ["catalog", "Services & products", "🏷"],
  ["settings", "Settings", "⚙"],
] as const;

const POLL_MS = 10_000;
const ICON: Record<string, string> = {
  booking_created: "📅",
  booking_rescheduled: "🔁",
  booking_cancelled: "✖",
  order_created: "🛍",
  order_cancelled: "✖",
  handoff: "🙋",
};

export type AdminProps = { query: URLSearchParams; sub: string; refreshKey: number; go: (path: string) => void };

export function go(path: string) {
  window.location.hash = `#/admin${path ? "/" + path : ""}`;
}

function beep() {
  try {
    const ctx = new AudioContext();
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.connect(g);
    g.connect(ctx.destination);
    o.frequency.value = 880;
    g.gain.setValueAtTime(0.08, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.35);
    o.start();
    o.stop(ctx.currentTime + 0.35);
  } catch {
    /* audio not available */
  }
}

export function AdminApp({ path }: { path: string }) {
  const [admin, setAdmin] = useState<{ name: string; email: string } | null>(null);
  const [businessName, setBusinessName] = useState("");
  const [checking, setChecking] = useState(!!session.token);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [unread, setUnread] = useState(0);
  const [toasts, setToasts] = useState<Alert[]>([]);
  const [bellOpen, setBellOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const latestId = useRef(0);

  const [page, queryString = ""] = path.replace(/^\/admin\/?/, "").split("?");
  const query = new URLSearchParams(queryString);

  useEffect(() => {
    setUnauthorizedHandler(() => setAdmin(null));
    if (!session.token) return;
    get("/me")
      .then((r) => {
        setAdmin(r.admin);
        setBusinessName(r.business_name);
      })
      .catch(() => setAdmin(null))
      .finally(() => setChecking(false));
  }, []);

  // Poll for new alerts: new booking, cancellation, new order, customer asking for a person.
  const poll = useCallback(async (first = false) => {
    try {
      const r = await get(`/notifications?limit=20${first ? "" : `&after_id=${latestId.current}`}`);
      setUnread(r.unread);
      if (first) {
        setAlerts(r.items);
      } else if (r.items.length) {
        setAlerts((a) => [...r.items, ...a].slice(0, 30));
        setToasts((t) => [...r.items, ...t].slice(0, 4));
        setRefreshKey((k) => k + 1);
        beep();
        if ("Notification" in window && Notification.permission === "granted") {
          r.items.forEach((n: Alert) => new Notification(n.title, { body: n.body }));
        }
      }
      latestId.current = Math.max(latestId.current, r.latest_id);
    } catch {
      /* offline: try again next tick */
    }
  }, []);

  useEffect(() => {
    if (!admin) return;
    poll(true);
    const t = setInterval(() => poll(), POLL_MS);
    return () => clearInterval(t);
  }, [admin, poll]);

  useEffect(() => {
    if (!toasts.length) return;
    const t = setTimeout(() => setToasts((x) => x.slice(0, -1)), 9000);
    return () => clearTimeout(t);
  }, [toasts]);

  useEffect(() => setNavOpen(false), [page]);

  const openAlert = (a: Alert) => {
    setBellOpen(false);
    setToasts((t) => t.filter((x) => x.id !== a.id));
    if (!a.read) {
      send("POST", `/notifications/read?ids=${a.id}`).catch(() => {});
      setAlerts((list) => list.map((x) => (x.id === a.id ? { ...x, read: true } : x)));
      setUnread((u) => Math.max(0, u - 1));
    }
    if (a.link) go(a.link);
  };

  const markAllRead = async () => {
    await send("POST", "/notifications/read");
    setAlerts((list) => list.map((x) => ({ ...x, read: true })));
    setUnread(0);
  };

  const logout = async () => {
    await send("POST", "/logout").catch(() => {});
    session.clear();
    setAdmin(null);
  };

  if (checking) return <div className="admin-loading">Loading…</div>;
  if (!admin)
    return (
      <Login
        onLogin={(a, biz) => {
          setAdmin(a);
          setBusinessName(biz);
        }}
      />
    );

  const props: AdminProps = { query, sub: page.split("/").slice(1).join("/"), refreshKey, go };
  const Page = { "": Dashboard, bookings: Bookings, orders: Orders, customers: Customers, chats: Chats, catalog: Catalog, settings: SettingsPage }[
    page.split("/")[0]
  ];

  return (
    <div className={`admin-shell ${navOpen ? "nav-open" : ""}`}>
      <aside className="sidebar">
        <div className="sidebar__brand">
          <span className="sidebar__logo">✿</span>
          <div>
            <strong>{businessName}</strong>
            <span>Admin panel</span>
          </div>
        </div>
        <nav>
          {NAV.map(([p, label, icon]) => (
            <a key={p} href={`#/admin${p ? "/" + p : ""}`} className={page.split("/")[0] === p ? "is-active" : ""}>
              <span className="nav-icon" aria-hidden>
                {icon}
              </span>
              {label}
            </a>
          ))}
        </nav>
        <div className="sidebar__foot">
          <a href="#/" target="_blank" rel="noreferrer">
            View website ↗
          </a>
          <div className="me">
            <span className="avatar">{admin.name.slice(0, 1).toUpperCase()}</span>
            <div>
              <strong>{admin.name}</strong>
              <span>{admin.email}</span>
            </div>
          </div>
          <button className="btn btn--ghost btn--block" onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <div className="nav-scrim" onClick={() => setNavOpen(false)} />

      <div className="main">
        <header className="topbar">
          <button className="hamburger" onClick={() => setNavOpen(true)} aria-label="Open menu">
            ☰
          </button>
          <div className="topbar__spacer" />
          {"Notification" in window && Notification.permission === "default" && (
            <button className="btn btn--ghost btn--sm" onClick={() => Notification.requestPermission().then(() => setRefreshKey((k) => k + 1))}>
              Enable desktop alerts
            </button>
          )}
          <div className="bell-wrap">
            <button className={`bell ${unread ? "has-unread" : ""}`} onClick={() => setBellOpen((o) => !o)} aria-label={`Alerts, ${unread} unread`}>
              🔔{unread > 0 && <span className="bell__count">{unread > 99 ? "99+" : unread}</span>}
            </button>
            {bellOpen && (
              <div className="bell-menu">
                <div className="bell-menu__head">
                  <strong>Alerts</strong>
                  {unread > 0 && (
                    <button className="link" onClick={markAllRead}>
                      Mark all read
                    </button>
                  )}
                </div>
                {alerts.length === 0 && <p className="muted pad">No alerts yet. New bookings and orders will show up here.</p>}
                {alerts.map((a) => (
                  <button key={a.id} className={`alert-row ${a.read ? "" : "is-unread"}`} onClick={() => openAlert(a)}>
                    <span className="alert-row__icon">{ICON[a.kind] ?? "•"}</span>
                    <span className="alert-row__text">
                      <strong>{a.title}</strong>
                      <span>{a.body}</span>
                      <time>{a.at}</time>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </header>

        <main className="content" onClick={() => bellOpen && setBellOpen(false)}>
          {Page ? <Page {...props} /> : <p>Page not found.</p>}
        </main>
      </div>

      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <button key={t.id} className={`toast toast--${t.kind}`} onClick={() => openAlert(t)}>
            <span className="toast__icon">{ICON[t.kind] ?? "•"}</span>
            <span>
              <strong>{t.title}</strong>
              <span>{t.body}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

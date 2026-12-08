import { useEffect, useState } from "react";
import type { AdminProps } from "./AdminApp";
import { Order, get, send } from "./api";
import { Empty, ErrorNote, PageHeader, Search, Status, Tabs, useDebounced, useLoad } from "./ui";

type View = "open" | "" | "completed" | "cancelled";

const NEXT: Record<Order["status"], [string, string, string?][]> = {
  confirmed: [
    ["ready", "Ready for pickup"],
    ["shipped", "Mark shipped"],
    ["cancelled", "Cancel", "danger"],
  ],
  ready: [
    ["completed", "Picked up"],
    ["cancelled", "Cancel", "danger"],
  ],
  shipped: [["completed", "Delivered"]],
  completed: [],
  cancelled: [],
};

export function Orders({ query, refreshKey }: AdminProps) {
  const ref = query.get("ref") || "";
  const [view, setView] = useState<View>(ref ? "" : ((query.get("status") as View) ?? "open"));
  const [q, setQ] = useState(ref);
  const [actionError, setActionError] = useState<string | null>(null);
  const dq = useDebounced(q);

  useEffect(() => {
    if (ref) {
      setView("");
      setQ(ref);
    }
  }, [ref]);

  const { data, error, loading, reload } = useLoad<{ orders: Order[] }>(() => get(`/orders?status=${view}&q=${encodeURIComponent(dq)}`), [view, dq, refreshKey]);

  const move = async (o: Order, status: string) => {
    if (status === "cancelled" && !window.confirm(`Cancel order ${o.reference}? Stock goes back on the shelf and the customer is emailed if email is set up.`)) return;
    setActionError(null);
    try {
      await send("PATCH", `/orders/${o.id}`, { status });
      reload();
    } catch (e: any) {
      setActionError(e.message);
    }
  };

  return (
    <>
      <PageHeader title="Orders" sub="Product orders placed through the chat." />
      <div className="toolbar">
        <Tabs<View>
          value={view}
          onChange={setView}
          options={[
            ["open", "To do"],
            ["completed", "Completed"],
            ["cancelled", "Cancelled"],
            ["", "All"],
          ]}
        />
        <Search value={q} onChange={setQ} placeholder="Search name, email, ref…" />
      </div>
      <ErrorNote error={error || actionError} />

      {loading && !data ? (
        <div className="skeleton" />
      ) : !data?.orders.length ? (
        <section className="panel">
          <Empty>{view === "open" ? "No open orders. You're all caught up." : "No orders match."}</Empty>
        </section>
      ) : (
        <div className="order-grid">
          {data.orders.map((o) => (
            <article key={o.id} className={`order-card ${o.reference === ref ? "is-highlight" : ""}`}>
              <header>
                <code>{o.reference}</code>
                <Status value={o.status} />
              </header>
              <div className="order-card__who">
                <strong>{o.customer.name}</strong>
                <span>
                  <a href={`tel:${o.customer.phone}`}>{o.customer.phone}</a> · <a href={`mailto:${o.customer.email}`}>{o.customer.email}</a>
                </span>
              </div>
              <ul className="order-card__items">
                {o.items.map((i) => (
                  <li key={i.sku}>
                    <span>
                      {i.quantity} × {i.name}
                    </span>
                    <span>{i.unit_price}</span>
                  </li>
                ))}
              </ul>
              <div className="order-card__total">
                <span>
                  {o.fulfillment === "delivery" ? `🚚 Delivery: ${o.address}` : "🏬 Pickup in store"}
                  <br />
                  <small className="muted">Placed {o.placed_at}</small>
                </span>
                <strong>{o.total}</strong>
              </div>
              {NEXT[o.status].length > 0 && (
                <footer>
                  {NEXT[o.status]
                    .filter(([s]) => !(s === "ready" && o.fulfillment === "delivery") && !(s === "shipped" && o.fulfillment === "pickup"))
                    .map(([s, label, kind]) => (
                      <button key={s} className={`btn btn--sm ${kind === "danger" ? "btn--danger" : ""}`} onClick={() => move(o, s)}>
                        {label}
                      </button>
                    ))}
                </footer>
              )}
            </article>
          ))}
        </div>
      )}
    </>
  );
}

import type { Action } from "./api";

/** Structured confirmation cards for things the assistant actually did (from real tool results). */
export function ActionCard({ action }: { action: Action }) {
  const r = action.result;
  switch (action.tool) {
    case "create_booking":
    case "reschedule_booking":
    case "cancel_booking": {
      const b = r.booking;
      const title = { create_booking: "Booking confirmed", reschedule_booking: "Booking moved", cancel_booking: "Booking cancelled" }[action.tool];
      return (
        <div className={`card ${b.status === "cancelled" ? "card--muted" : ""}`}>
          <div className="card__head">
            <span className="card__icon" aria-hidden>📅</span>
            <span>{title}</span>
            <code className="card__ref">{b.reference}</code>
          </div>
          <dl>
            <dt>Service</dt><dd>{b.service}</dd>
            <dt>When</dt><dd>{b.start} – {b.end}</dd>
            <dt>Price</dt><dd>{b.price}</dd>
          </dl>
        </div>
      );
    }
    case "create_order":
    case "cancel_order":
    case "get_order_status": {
      const o = r.order;
      const title = { create_order: "Order placed", cancel_order: "Order cancelled", get_order_status: "Order status" }[action.tool];
      return (
        <div className={`card ${o.status === "cancelled" ? "card--muted" : ""}`}>
          <div className="card__head">
            <span className="card__icon" aria-hidden>🛍️</span>
            <span>{title}</span>
            <code className="card__ref">{o.reference}</code>
          </div>
          <ul className="card__items">
            {o.items.map((i: any) => (
              <li key={i.sku}>
                <span>{i.quantity} × {i.name}</span>
                <span>{i.unit_price}</span>
              </li>
            ))}
          </ul>
          <dl>
            <dt>Total</dt><dd><strong>{o.total}</strong></dd>
            <dt>Status</dt><dd className="cap">{o.status} · {o.fulfillment}</dd>
          </dl>
        </div>
      );
    }
    case "request_human_handoff":
      return (
        <div className="card card--handoff">
          <div className="card__head">
            <span className="card__icon" aria-hidden>🙋</span>
            <span>Passed to our team</span>
          </div>
          <p>{r.message}</p>
        </div>
      );
    default:
      return null;
  }
}

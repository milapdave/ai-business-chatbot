import { useState } from "react";
import type { AdminProps } from "./AdminApp";
import { Booking, Customer, Order, get } from "./api";
import { Empty, ErrorNote, Modal, PageHeader, Search, Status, useDebounced, useLoad } from "./ui";

type Row = Customer & { since: string; bookings: number; orders: number; spent: string };

export function Customers({ refreshKey, go }: AdminProps) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const dq = useDebounced(q);
  const { data, error } = useLoad<{ customers: Row[] }>(() => get(`/customers?q=${encodeURIComponent(dq)}`), [dq, refreshKey]);

  return (
    <>
      <PageHeader title="Customers" sub="Everyone who booked or ordered through the assistant." />
      <div className="toolbar">
        <Search value={q} onChange={setQ} placeholder="Search name, email, phone…" />
      </div>
      <ErrorNote error={error} />
      <section className="panel panel--flush">
        {!data ? (
          <div className="skeleton" />
        ) : data.customers.length === 0 ? (
          <Empty>No customers yet.</Empty>
        ) : (
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Contact</th>
                  <th className="num">Bookings</th>
                  <th className="num">Orders</th>
                  <th className="num">Product spend</th>
                  <th>Customer since</th>
                </tr>
              </thead>
              <tbody>
                {data.customers.map((c) => (
                  <tr key={c.id} className="is-link" onClick={() => setOpen(c.id)}>
                    <td>
                      <strong>{c.name}</strong>
                    </td>
                    <td className="muted">
                      {c.email}
                      <br />
                      {c.phone}
                    </td>
                    <td className="num">{c.bookings}</td>
                    <td className="num">{c.orders}</td>
                    <td className="num">{c.spent}</td>
                    <td>{c.since}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {open && <CustomerDetail id={open} onClose={() => setOpen(null)} go={go} />}
    </>
  );
}

function CustomerDetail({ id, onClose, go }: { id: number; onClose: () => void; go: (p: string) => void }) {
  const { data, error } = useLoad<{ customer: Customer & { since: string }; bookings: Booking[]; orders: Order[]; chats: { id: string; updated_at: string }[] }>(
    () => get(`/customers/${id}`),
    [id],
  );
  return (
    <Modal title={data?.customer.name ?? "Customer"} onClose={onClose}>
      <ErrorNote error={error} />
      {data && (
        <div className="detail">
          <p className="muted">
            <a href={`mailto:${data.customer.email}`}>{data.customer.email}</a> · <a href={`tel:${data.customer.phone}`}>{data.customer.phone}</a> · since {data.customer.since}
          </p>
          <h3>Bookings ({data.bookings.length})</h3>
          {data.bookings.length === 0 && <p className="muted">None.</p>}
          <ul className="mini-list">
            {data.bookings.map((b) => (
              <li key={b.id}>
                <span>
                  {b.start} · {b.service}
                </span>
                <Status value={b.status} />
              </li>
            ))}
          </ul>
          <h3>Orders ({data.orders.length})</h3>
          {data.orders.length === 0 && <p className="muted">None.</p>}
          <ul className="mini-list">
            {data.orders.map((o) => (
              <li key={o.id}>
                <span>
                  {o.placed_at} · {o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")} · {o.total}
                </span>
                <Status value={o.status} />
              </li>
            ))}
          </ul>
          {data.chats.length > 0 && (
            <>
              <h3>Chats</h3>
              <ul className="mini-list">
                {data.chats.map((c) => (
                  <li key={c.id}>
                    <button className="link" onClick={() => go(`chats/${c.id}`)}>
                      Conversation, {c.updated_at}
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </Modal>
  );
}

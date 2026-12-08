import { FormEvent, useEffect, useState } from "react";
import type { AdminProps } from "./AdminApp";
import { Booking, get, send } from "./api";
import { Empty, ErrorNote, Modal, PageHeader, Search, Status, Tabs, friendlyDate, useDebounced, useLoad } from "./ui";

type View = "today" | "upcoming" | "past" | "all";

export function Bookings({ query, refreshKey }: AdminProps) {
  const ref = query.get("ref") || "";
  const [view, setView] = useState<View>(ref ? "all" : "upcoming");
  const [q, setQ] = useState(ref);
  const [status, setStatus] = useState("");
  const [creating, setCreating] = useState(false);
  const [moving, setMoving] = useState<Booking | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const dq = useDebounced(q);

  useEffect(() => {
    if (ref) {
      setView("all");
      setQ(ref);
    }
  }, [ref]);

  const { data, error, loading, reload } = useLoad<{ bookings: Booking[] }>(
    () => get(`/bookings?view=${view}&status=${status}&q=${encodeURIComponent(dq)}`),
    [view, status, dq, refreshKey],
  );

  const update = async (b: Booking, patch: Record<string, unknown>, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setActionError(null);
    try {
      await send("PATCH", `/bookings/${b.id}`, patch);
      reload();
    } catch (e: any) {
      setActionError(e.message);
    }
  };

  // Group rows by day for a calendar-like read.
  const groups: [string, Booking[]][] = [];
  for (const b of data?.bookings ?? []) {
    const last = groups[groups.length - 1];
    if (last && last[0] === b.date) last[1].push(b);
    else groups.push([b.date, [b]]);
  }

  return (
    <>
      <PageHeader title="Bookings" sub="Appointments booked by the AI assistant or added by you.">
        <button className="btn btn--primary" onClick={() => setCreating(true)}>
          + New booking
        </button>
      </PageHeader>

      <div className="toolbar">
        <Tabs<View>
          value={view}
          onChange={setView}
          options={[
            ["today", "Today"],
            ["upcoming", "Upcoming"],
            ["past", "Past"],
            ["all", "All"],
          ]}
        />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
          <option value="">Any status</option>
          <option value="confirmed">Confirmed</option>
          <option value="completed">Completed</option>
          <option value="no_show">No-show</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <Search value={q} onChange={setQ} placeholder="Search name, email, phone, ref…" />
      </div>

      <ErrorNote error={error || actionError} />

      <section className="panel panel--flush">
        {loading && !data ? (
          <div className="skeleton" />
        ) : groups.length === 0 ? (
          <Empty>No bookings match.</Empty>
        ) : (
          groups.map(([day, rows]) => (
            <div key={day} className="day-group">
              <div className="day-group__head">
                {friendlyDate(day)} <span className="muted">· {rows.filter((r) => r.status !== "cancelled").length} booked</span>
              </div>
              {rows.map((b) => (
                <div key={b.id} className={`row-card ${b.reference === ref ? "is-highlight" : ""} ${b.status === "cancelled" ? "is-dim" : ""}`}>
                  <div className="row-card__time">
                    <strong>{b.time}</strong>
                    <span>{b.end}</span>
                  </div>
                  <div className="row-card__main">
                    <strong>{b.service}</strong>
                    <span>
                      {b.customer.name} · <a href={`tel:${b.customer.phone}`}>{b.customer.phone}</a> · <a href={`mailto:${b.customer.email}`}>{b.customer.email}</a>
                    </span>
                    {b.notes && <span className="row-card__note">“{b.notes}”</span>}
                  </div>
                  <div className="row-card__meta">
                    <code>{b.reference}</code>
                    <span>{b.price}</span>
                  </div>
                  <Status value={b.status} />
                  <div className="row-card__actions">
                    {b.status === "confirmed" && (
                      <>
                        <button className="btn btn--sm" onClick={() => update(b, { status: "completed" })}>
                          Done
                        </button>
                        <button className="btn btn--sm btn--ghost" onClick={() => setMoving(b)}>
                          Move
                        </button>
                        <button className="btn btn--sm btn--ghost" onClick={() => update(b, { status: "no_show" })}>
                          No-show
                        </button>
                        <button className="btn btn--sm btn--danger" onClick={() => update(b, { status: "cancelled" }, `Cancel ${b.service} for ${b.customer.name}? They'll get an email if email is set up.`)}>
                          Cancel
                        </button>
                      </>
                    )}
                    {b.status === "no_show" && (
                      <button className="btn btn--sm btn--ghost" onClick={() => update(b, { status: "completed" })}>
                        Mark done
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ))
        )}
      </section>

      {creating && (
        <NewBooking
          onClose={() => setCreating(false)}
          onDone={() => {
            setCreating(false);
            reload();
          }}
        />
      )}
      {moving && (
        <MoveBooking
          booking={moving}
          onClose={() => setMoving(null)}
          onDone={() => {
            setMoving(null);
            reload();
          }}
        />
      )}
    </>
  );
}

function MoveBooking({ booking, onClose, onDone }: { booking: Booking; onClose: () => void; onDone: () => void }) {
  const [date, setDate] = useState(booking.date);
  const [time, setTime] = useState(booking.time);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await send("PATCH", `/bookings/${booking.id}`, { start_time: `${date}T${time}` });
      onDone();
    } catch (err: any) {
      setError(err.message);
    }
  };
  return (
    <Modal title={`Move ${booking.reference}`} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <p className="muted">
          {booking.service} for {booking.customer.name}
        </p>
        <div className="form-row">
          <label>
            Date
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </label>
          <label>
            Time
            <input type="time" step={1800} value={time} onChange={(e) => setTime(e.target.value)} required />
          </label>
        </div>
        <ErrorNote error={error} />
        <div className="form-actions">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Close
          </button>
          <button className="btn btn--primary">Move booking</button>
        </div>
      </form>
    </Modal>
  );
}

function NewBooking({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { data } = useLoad<{ services: { id: number; name: string; duration_minutes: number; price: number; active: boolean }[] }>(() => get("/services"), []);
  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);
  const [form, setForm] = useState({ name: "", email: "", phone: "", service_id: "", date: tomorrow, time: "10:00", notes: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await send("POST", "/bookings", {
        customer: { name: form.name, email: form.email, phone: form.phone },
        service_id: Number(form.service_id),
        start_time: `${form.date}T${form.time}`,
        notes: form.notes,
      });
      onDone();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <Modal title="New booking" onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <p className="muted">For phone calls and walk-ins. Opening hours and capacity are still checked.</p>
        <label>
          Customer name
          <input value={form.name} onChange={set("name")} required />
        </label>
        <div className="form-row">
          <label>
            Email
            <input type="email" value={form.email} onChange={set("email")} required />
          </label>
          <label>
            Phone
            <input value={form.phone} onChange={set("phone")} required />
          </label>
        </div>
        <label>
          Service
          <select value={form.service_id} onChange={set("service_id")} required>
            <option value="">Choose…</option>
            {data?.services
              .filter((s) => s.active)
              .map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.duration_minutes} min, ${s.price.toFixed(2)})
                </option>
              ))}
          </select>
        </label>
        <div className="form-row">
          <label>
            Date
            <input type="date" value={form.date} onChange={set("date")} required />
          </label>
          <label>
            Time
            <input type="time" step={1800} value={form.time} onChange={set("time")} required />
          </label>
        </div>
        <label>
          Notes
          <input value={form.notes} onChange={set("notes")} placeholder="Optional" />
        </label>
        <ErrorNote error={error} />
        <div className="form-actions">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Close
          </button>
          <button className="btn btn--primary">Create booking</button>
        </div>
      </form>
    </Modal>
  );
}

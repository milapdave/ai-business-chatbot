import type { AdminProps } from "./AdminApp";
import { Alert, Booking, get } from "./api";
import { BarChart } from "./BarChart";
import { Empty, ErrorNote, PageHeader, Status, useLoad } from "./ui";

type Overview = {
  now: string;
  stats: { today_bookings: number; upcoming_week: number; revenue_30d: string; new_customers_30d: number; open_orders: number; followups: number };
  today: Booking[];
  series: { date: string; bookings: number; revenue: number }[];
  recent: Alert[];
};

export function Dashboard({ refreshKey, go }: AdminProps) {
  const { data, error } = useLoad<Overview>(() => get("/overview"), [refreshKey]);
  if (error) return <ErrorNote error={error} />;
  if (!data) return <div className="skeleton" />;
  const s = data.stats;
  const greeting = new Date().getHours() < 12 ? "Good morning" : new Date().getHours() < 18 ? "Good afternoon" : "Good evening";

  const cards: [string, string | number, string, string][] = [
    ["Today's appointments", s.today_bookings, "bookings", "bookings"],
    ["Booked next 7 days", s.upcoming_week, "bookings", "bookings"],
    ["Revenue, last 30 days", s.revenue_30d, "services + products", "orders"],
    ["Open orders", s.open_orders, "to prepare or ship", "orders?status=open"],
    ["New customers", s.new_customers_30d, "last 30 days", "customers"],
    ["Need follow-up", s.followups, "customers asked for a person", "chats?followup=1"],
  ];

  return (
    <>
      <PageHeader title={greeting} sub={`Here's what's happening today, ${new Date(data.now.replace(" ", "T")).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}.`} />

      <div className="stat-grid">
        {cards.map(([label, value, hint, link]) => (
          <button key={label} className={`stat-card ${label === "Need follow-up" && Number(value) > 0 ? "stat-card--attention" : ""}`} onClick={() => go(link)}>
            <span className="stat-card__label">{label}</span>
            <strong className="stat-card__value">{value}</strong>
            <span className="stat-card__hint">{hint}</span>
          </button>
        ))}
      </div>

      <div className="grid-2">
        <section className="panel">
          <div className="panel__head">
            <h2>Today's schedule</h2>
            <button className="link" onClick={() => go("bookings")}>
              All bookings →
            </button>
          </div>
          {data.today.length === 0 ? (
            <Empty>No appointments today.</Empty>
          ) : (
            <ul className="schedule">
              {data.today.map((b) => (
                <li key={b.id} onClick={() => go(`bookings?ref=${b.reference}`)}>
                  <span className="schedule__time">
                    {b.time}
                    <small>{b.duration_minutes} min</small>
                  </span>
                  <span className="schedule__what">
                    <strong>{b.service}</strong>
                    <span>
                      {b.customer.name} · {b.customer.phone}
                    </span>
                  </span>
                  <Status value={b.status} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="panel">
          <div className="panel__head">
            <h2>Latest activity</h2>
          </div>
          {data.recent.length === 0 ? (
            <Empty>Nothing yet. New bookings and orders from the chat will appear here.</Empty>
          ) : (
            <ul className="activity">
              {data.recent.map((a) => (
                <li key={a.id} onClick={() => a.link && go(a.link)} className={a.link ? "is-link" : ""}>
                  <span className={`dot-kind dot-kind--${a.kind}`} />
                  <span>
                    <strong>{a.title}</strong>
                    <span className="muted">{a.body}</span>
                  </span>
                  <time>{a.at.slice(5)}</time>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="grid-2">
        <section className="panel">
          <BarChart title="Appointments per day" color="#2c6656" data={data.series.map((d) => ({ label: d.date, value: d.bookings }))} />
        </section>
        <section className="panel">
          <BarChart
            title="Product sales per day"
            color="#c46d4b"
            data={data.series.map((d) => ({ label: d.date, value: d.revenue }))}
            format={(v) => `$${v >= 1000 ? (v / 1000).toFixed(1) + "k" : Math.round(v)}`}
          />
        </section>
      </div>
    </>
  );
}

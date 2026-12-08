import { FormEvent, useEffect, useState } from "react";
import type { AdminProps } from "./AdminApp";
import { get, send } from "./api";
import { ErrorNote, PageHeader, useLoad } from "./ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

type Biz = {
  business_name: string;
  tagline: string;
  address: string;
  phone: string;
  welcome_message: string;
  opening_hour: number;
  closing_hour: number;
  closed_weekdays: number[];
  concurrent_capacity: number;
  min_lead_minutes: number;
  max_days_ahead: number;
  notify_email: string | null;
  extra_instructions: string;
};

export function SettingsPage(_: AdminProps) {
  const { data, error } = useLoad<{ settings: Biz; email_configured: boolean; demo_mode: boolean }>(() => get("/settings"), []);
  const [f, setF] = useState<Biz | null>(null);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [demoMsg, setDemoMsg] = useState<string | null>(null);

  useEffect(() => {
    if (data) setF(data.settings);
  }, [data]);

  if (error) return <ErrorNote error={error} />;
  if (!f || !data) return <div className="skeleton" />;

  const set = <K extends keyof Biz>(k: K, v: Biz[K]) => {
    setF({ ...f, [k]: v });
    setSaved(false);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    try {
      const r = await send("PUT", "/settings", { ...f, notify_email: f.notify_email || null });
      setF(r.settings);
      setSaved(true);
    } catch (err: any) {
      setSaveError(err.message);
    }
  };

  const loadDemo = async () => {
    if (!window.confirm("Replace all customers, bookings, orders and chats with fresh sample data?")) return;
    const r = await send("POST", "/demo-data");
    setDemoMsg(`Loaded ${r.customers} customers, ${r.bookings} bookings, ${r.orders} orders and ${r.chats} chats.`);
  };

  return (
    <>
      <PageHeader title="Settings" sub="Your business details and booking rules. The assistant uses these straight away." />
      <form className="settings" onSubmit={submit}>
        <section className="panel">
          <h2>Business</h2>
          <div className="form">
            <div className="form-row">
              <label>
                Business name
                <input value={f.business_name} onChange={(e) => set("business_name", e.target.value)} required />
              </label>
              <label>
                Tagline
                <input value={f.tagline} onChange={(e) => set("tagline", e.target.value)} />
              </label>
            </div>
            <div className="form-row">
              <label>
                Address
                <input value={f.address} onChange={(e) => set("address", e.target.value)} />
              </label>
              <label>
                Phone
                <input value={f.phone} onChange={(e) => set("phone", e.target.value)} />
              </label>
            </div>
            <label>
              Chat welcome message
              <textarea rows={2} value={f.welcome_message} onChange={(e) => set("welcome_message", e.target.value)} />
            </label>
          </div>
        </section>

        <section className="panel">
          <h2>Opening hours & bookings</h2>
          <div className="form">
            <div className="form-row">
              <label>
                Opens at
                <select value={f.opening_hour} onChange={(e) => set("opening_hour", Number(e.target.value))}>
                  {Array.from({ length: 24 }, (_, h) => (
                    <option key={h} value={h}>
                      {String(h).padStart(2, "0")}:00
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Closes at
                <select value={f.closing_hour} onChange={(e) => set("closing_hour", Number(e.target.value))}>
                  {Array.from({ length: 24 }, (_, h) => h + 1).map((h) => (
                    <option key={h} value={h}>
                      {String(h).padStart(2, "0")}:00
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <fieldset className="days">
              <legend>Open days</legend>
              {DAYS.map((d, i) => (
                <label key={d} className={`day-chip ${f.closed_weekdays.includes(i) ? "" : "is-on"}`}>
                  <input
                    type="checkbox"
                    checked={!f.closed_weekdays.includes(i)}
                    onChange={(e) => set("closed_weekdays", e.target.checked ? f.closed_weekdays.filter((x) => x !== i) : [...f.closed_weekdays, i])}
                  />
                  {d}
                </label>
              ))}
            </fieldset>
            <div className="form-row form-row--3">
              <label>
                Appointments at the same time
                <input type="number" min={1} max={50} value={f.concurrent_capacity} onChange={(e) => set("concurrent_capacity", Number(e.target.value))} />
                <small>e.g. number of staff or chairs</small>
              </label>
              <label>
                Minimum notice (minutes)
                <input type="number" min={0} value={f.min_lead_minutes} onChange={(e) => set("min_lead_minutes", Number(e.target.value))} />
              </label>
              <label>
                Book up to (days ahead)
                <input type="number" min={1} max={365} value={f.max_days_ahead} onChange={(e) => set("max_days_ahead", Number(e.target.value))} />
              </label>
            </div>
          </div>
        </section>

        <section className="panel">
          <h2>Alerts</h2>
          <div className="form">
            <label>
              Email me about new bookings, cancellations and orders
              <input type="email" placeholder="owner@yourbusiness.com" value={f.notify_email ?? ""} onChange={(e) => set("notify_email", e.target.value)} />
              <small>
                {data.email_configured
                  ? "Email sending is set up. Customers also get confirmation emails."
                  : "Email sending is not set up yet (SMTP settings in backend/.env). Alerts still appear in this panel with a sound."}
              </small>
            </label>
          </div>
        </section>

        <section className="panel">
          <h2>Assistant</h2>
          <div className="form">
            <label>
              Extra instructions for the AI
              <textarea
                rows={4}
                placeholder="e.g. Always mention our 10% student discount. Recommend a Classic Facial to anyone booking a massage."
                value={f.extra_instructions}
                onChange={(e) => set("extra_instructions", e.target.value)}
              />
            </label>
          </div>
        </section>

        <div className="settings__save">
          <ErrorNote error={saveError} />
          {saved && <span className="saved">✓ Saved</span>}
          <button className="btn btn--primary">Save settings</button>
        </div>
      </form>

      {data.demo_mode && (
        <section className="panel">
          <h2>Demo data</h2>
          <p className="muted">Reset the panel with two weeks of realistic sample bookings, orders and chats. Only available in demo mode.</p>
          <button className="btn btn--ghost" onClick={loadDemo}>
            Reload sample data
          </button>
          {demoMsg && <p className="saved">{demoMsg}</p>}
        </section>
      )}
    </>
  );
}

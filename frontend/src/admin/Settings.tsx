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
  industry: string;
  logo: string;
  hero_title: string;
  hero_text: string;
  highlights: [string, string][];
  suggestions: string[];
};

type Template = { id: string; label: string; summary: string; logo: string; business_name: string; services: string[]; products: number };
type TemplateList = { current: string; demo_mode: boolean; blocked: string | null; templates: Template[] };

/** Highlights are edited one per line as "Bold part | rest of the line". */
const highlightsToText = (h: [string, string][]) => h.map(([a, b]) => (b ? `${a} | ${b}` : a)).join("\n");
const textToHighlights = (t: string): [string, string][] =>
  t
    .split("\n")
    .map((line) => line.split("|"))
    .filter(([a]) => a.trim())
    .map(([a, ...rest]) => [a.trim(), rest.join("|").trim()]);

function IndustryTemplates() {
  const { data, error } = useLoad<TemplateList>(() => get("/templates"), []);
  const [busy, setBusy] = useState<string | null>(null);
  const [applyError, setApplyError] = useState<string | null>(null);

  if (error) return <ErrorNote error={error} />;
  if (!data) return <div className="skeleton" />;

  const apply = async (t: Template) => {
    const what = data.demo_mode
      ? `Switch the demo to "${t.label}" (${t.business_name})?\n\nThis replaces the business details, website text, services, products and all sample customers, bookings, orders and chats.`
      : `Set up your business from the "${t.label}" template?\n\nThis replaces your business details, website text, services and products. Customers and chats are kept.`;
    if (!window.confirm(what)) return;
    setBusy(t.id);
    setApplyError(null);
    try {
      await send("POST", `/templates/${t.id}/apply`);
      // Reload so the sidebar, dashboard and every page pick up the new business.
      window.location.hash = "#/admin";
      window.location.reload();
    } catch (e: any) {
      setApplyError(e.message);
      setBusy(null);
    }
  };

  return (
    <section className="panel">
      <h2>Industry template</h2>
      <p className="muted">
        {data.demo_mode
          ? "Show each client a demo for their own kind of business. One click switches the website, chat assistant, catalogue and sample data."
          : "Start a new business from a ready-made setup, then adjust anything below and in Catalog."}
      </p>
      {data.blocked && <div className="note">{data.blocked}</div>}
      <ErrorNote error={applyError} />
      <div className="templates">
        {data.templates.map((t) => {
          const current = t.id === data.current;
          return (
            <article key={t.id} className={`template ${current ? "is-current" : ""}`}>
              <div className="template__head">
                <span className="template__logo" aria-hidden="true">
                  {t.logo}
                </span>
                <div>
                  <h3>{t.label}</h3>
                  <p className="muted">{t.business_name}</p>
                </div>
              </div>
              <p className="template__summary">{t.summary}</p>
              <p className="template__meta">
                {t.services.slice(0, 3).join(" · ")}
                {t.services.length > 3 ? " …" : ""}
                <br />
                {t.services.length} services · {t.products} products
              </p>
              {current ? (
                <span className="badge badge--confirmed">In use</span>
              ) : (
                <button type="button" className="btn btn--sm" disabled={!!busy || !!data.blocked} onClick={() => apply(t)}>
                  {busy === t.id ? "Switching…" : "Use this template"}
                </button>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}

export function SettingsPage(_: AdminProps) {
  const { data, error } = useLoad<{ settings: Biz; email_configured: boolean; demo_mode: boolean }>(() => get("/settings"), []);
  const [f, setF] = useState<Biz | null>(null);
  const [suggestionsText, setSuggestionsText] = useState("");
  const [highlightsText, setHighlightsText] = useState("");
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [demoMsg, setDemoMsg] = useState<string | null>(null);

  const fill = (b: Biz) => {
    setF(b);
    setSuggestionsText(b.suggestions.join("\n"));
    setHighlightsText(highlightsToText(b.highlights));
  };

  useEffect(() => {
    if (data) fill(data.settings);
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
      const r = await send("PUT", "/settings", {
        ...f,
        notify_email: f.notify_email || null,
        suggestions: suggestionsText.split("\n"),
        highlights: textToHighlights(highlightsText),
      });
      fill(r.settings);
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
      <IndustryTemplates />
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
          <h2>Website & chat</h2>
          <div className="form">
            <div className="form-row form-row--logo">
              <label>
                Logo symbol
                <input value={f.logo} maxLength={4} onChange={(e) => set("logo", e.target.value)} />
              </label>
              <label>
                Headline
                <input value={f.hero_title} maxLength={120} onChange={(e) => set("hero_title", e.target.value)} />
              </label>
            </div>
            <label>
              Intro text
              <textarea rows={2} maxLength={400} value={f.hero_text} onChange={(e) => set("hero_text", e.target.value)} />
            </label>
            <div className="form-row">
              <label>
                Highlights
                <textarea
                  rows={4}
                  value={highlightsText}
                  onChange={(e) => {
                    setHighlightsText(e.target.value);
                    setSaved(false);
                  }}
                />
                <small>One per line, up to 6: bold part | rest, e.g. "Book online | in seconds"</small>
              </label>
              <label>
                Chat suggestion buttons
                <textarea
                  rows={4}
                  value={suggestionsText}
                  onChange={(e) => {
                    setSuggestionsText(e.target.value);
                    setSaved(false);
                  }}
                />
                <small>One per line, up to 6. Shown as quick replies when the chat opens.</small>
              </label>
            </div>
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

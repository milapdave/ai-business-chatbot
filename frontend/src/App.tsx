import { useEffect, useState } from "react";
import { AdminApp } from "./admin/AdminApp";
import { api, PublicConfig } from "./api";
import { ChatWidget } from "./ChatWidget";

function useHash() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

/** Business details for the website and chat. Retries while the server is starting (free hosts sleep). */
function useConfig(reloadKey: unknown) {
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    let stop = false;
    let retry: number | undefined;
    const slowTimer = window.setTimeout(() => setSlow(true), 4000);
    const load = () =>
      api
        .config()
        .then((c) => !stop && setConfig(c))
        .catch(() => {
          if (!stop) retry = window.setTimeout(load, 5000);
        })
        .finally(() => !stop && clearTimeout(slowTimer));
    load();
    return () => {
      stop = true;
      clearTimeout(retry);
      clearTimeout(slowTimer);
    };
  }, [reloadKey]);
  return { config, slow: slow && !config };
}

export default function App() {
  const hash = useHash();
  const embedded = new URLSearchParams(window.location.search).has("embed");
  const inAdmin = hash.startsWith("#/admin");
  const { config, slow } = useConfig(inAdmin);

  useEffect(() => {
    if (config) document.title = inAdmin ? `Admin · ${config.business_name}` : config.business_name;
  }, [config, inAdmin]);

  if (hash === "#admin") window.location.hash = "#/admin"; // old link
  if (inAdmin && !embedded) return <AdminApp path={hash.slice(1)} />;

  const chat = config && (
    <ChatWidget embedded={embedded} businessName={config.business_name} logo={config.logo} welcome={config.welcome_message} suggestions={config.suggestions} />
  );

  // ?embed=1 renders only the chat, full-size, for use inside an <iframe> on any website.
  if (embedded) return chat || <p className="site-loading">{slow ? "Starting the assistant…" : ""}</p>;

  if (!config) {
    return (
      <div className="site">
        <div className="hero hero--loading" aria-busy="true">
          <span className="sk sk--eyebrow" />
          <span className="sk sk--title" />
          <span className="sk sk--text" />
          {slow && <p className="muted">Waking up the server, this can take up to a minute…</p>}
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="site">
        <nav className="site__nav">
          <span className="logo">
            {config.logo} {config.business_name}
          </span>
          <a href="#/admin">Staff login</a>
        </nav>
        <header className="hero">
          <p className="eyebrow">{config.tagline}</p>
          <h1>{config.hero_title || config.business_name}</h1>
          {config.hero_text && <p className="lede">{config.hero_text}</p>}
          {config.highlights.length > 0 && (
            <ul className="features">
              {config.highlights.map(([bold, rest]) => (
                <li key={bold}>
                  <b>{bold}</b> {rest}
                </li>
              ))}
            </ul>
          )}
          {(config.address || config.hours) && (
            <p className="visit">
              {config.address && <span>📍 {config.address}</span>}
              {config.hours && <span>🕘 {config.hours}</span>}
              {config.phone && <span>📞 {config.phone}</span>}
            </p>
          )}
        </header>
      </div>
      {chat}
    </>
  );
}

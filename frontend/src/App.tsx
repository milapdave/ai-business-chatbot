import { useEffect, useState } from "react";
import { AdminApp } from "./admin/AdminApp";
import { api, PublicConfig } from "./api";
import { ChatWidget } from "./ChatWidget";

const DEFAULT_CONFIG: PublicConfig = {
  business_name: "Bloom Salon & Spa",
  tagline: "Salon · Spa · Shop",
  address: "",
  phone: "",
  hours: "",
  welcome_message: "Hi! I can book or change appointments, place product orders and answer questions. What can I do for you today?",
  suggestions: ["Book a haircut tomorrow", "What services do you offer?", "Order shampoo for pickup", "Where is my order?"],
  demo_login: null,
};

function useHash() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export default function App() {
  const hash = useHash();
  const embedded = new URLSearchParams(window.location.search).has("embed");
  const [config, setConfig] = useState(DEFAULT_CONFIG);

  useEffect(() => {
    api.config().then(setConfig).catch(() => {});
  }, [hash.startsWith("#/admin")]);

  useEffect(() => {
    document.title = hash.startsWith("#/admin") ? `Admin · ${config.business_name}` : config.business_name;
  }, [config.business_name, hash]);

  if (hash === "#admin") window.location.hash = "#/admin"; // old link

  const chat = <ChatWidget embedded={embedded} businessName={config.business_name} welcome={config.welcome_message} suggestions={config.suggestions} />;

  // ?embed=1 renders only the chat, full-size, for use inside an <iframe> on any website.
  if (embedded) return chat;
  if (hash.startsWith("#/admin")) return <AdminApp path={hash.slice(1)} />;

  return (
    <>
      <div className="site">
        <nav className="site__nav">
          <span className="logo">✿ {config.business_name}</span>
          <a href="#/admin">Staff login</a>
        </nav>
        <header className="hero">
          <p className="eyebrow">{config.tagline}</p>
          <h1>Feel good, the easy way.</h1>
          <p className="lede">
            Book an appointment, order your favourite products or ask us anything. Our assistant is here around the clock, and it
            can actually get things done.
          </p>
          <ul className="features">
            <li><b>Book &amp; reschedule</b> appointments in seconds</li>
            <li><b>Order products</b> for pickup or delivery</li>
            <li><b>Track orders</b> and manage bookings</li>
            <li><b>Talk to a person</b> whenever you need one</li>
          </ul>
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

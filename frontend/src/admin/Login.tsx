import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import { send, session } from "./api";

type Props = { onLogin: (admin: { name: string; email: string }, businessName: string) => void };

export function Login({ onLogin }: Props) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState<{ email: string; password: string } | null>(null);
  const [business, setBusiness] = useState("");

  useEffect(() => {
    api
      .config()
      .then((c: any) => {
        setDemo(c.demo_login);
        setBusiness(c.business_name);
      })
      .catch(() => {});
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await send("POST", "/login", { email, password });
      session.set(r.token);
      onLogin(r.admin, business);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <form className="login__card" onSubmit={submit}>
        <div className="login__logo">✿</div>
        <h1>{business || "Admin"}</h1>
        <p className="muted">Sign in to manage bookings, orders and your AI assistant.</p>
        <label>
          Email
          <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        {error && <div className="note note--error">{error}</div>}
        <button className="btn btn--primary btn--block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        {demo && (
          <div className="demo-login">
            <span>
              Demo account: <code>{demo.email}</code> / <code>{demo.password}</code>
            </span>
            <button
              type="button"
              className="link"
              onClick={() => {
                setEmail(demo.email);
                setPassword(demo.password);
              }}
            >
              Fill in
            </button>
          </div>
        )}
        <a className="login__back" href="#/">
          ← Back to website
        </a>
      </form>
    </div>
  );
}

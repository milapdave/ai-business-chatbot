import { FormEvent, KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";
import { ActionCard } from "./ActionCard";
import { api, ApiError, ChatMessage, Customer } from "./api";
import { RichText } from "./RichText";

const STORAGE_KEY = "chatbot.conversation_id";
const MAX_CHARS = 2000;

type Props = { businessName: string; logo: string; welcome: string; suggestions: string[]; embedded?: boolean };

export function ChatWidget({ businessName, logo, welcome, suggestions, embedded = false }: Props) {
  const [open, setOpen] = useState(embedded);
  const [conversationId, setConversationId] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY));
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [customer, setCustomer] = useState<Customer>(null);
  const [needsHuman, setNeedsHuman] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aiReady, setAiReady] = useState<boolean | null>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const loadedRef = useRef(false);

  // Restore an earlier conversation once, and check that the AI backend is configured.
  useEffect(() => {
    if (!open || loadedRef.current) return;
    loadedRef.current = true;
    api.health().then((h) => setAiReady(h.llm_configured)).catch(() => setAiReady(false));
    if (conversationId) {
      api
        .history(conversationId)
        .then((h) => {
          setMessages(h.messages);
          setCustomer(h.customer);
          setNeedsHuman(h.needs_human);
        })
        .catch(() => {
          localStorage.removeItem(STORAGE_KEY);
          setConversationId(null);
        });
    }
  }, [open, conversationId]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending, error]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  const send = useCallback(
    async (text: string, retry = false) => {
      const message = text.trim();
      if (!message || sending) return;
      setError(null);
      setSending(true);
      if (!retry) {
        setMessages((m) => [...m, { role: "user", content: message }]);
        setInput("");
      } else {
        setMessages((m) => m.map((x, i) => (i === m.length - 1 ? { ...x, failed: false } : x)));
      }
      try {
        const res = await api.send(message, conversationId);
        if (res.conversation_id !== conversationId) {
          setConversationId(res.conversation_id);
          localStorage.setItem(STORAGE_KEY, res.conversation_id);
        }
        setCustomer(res.customer);
        setNeedsHuman(res.needs_human);
        setMessages((m) => [...m, { role: "assistant", content: res.reply, actions: res.actions }]);
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "Something went wrong.";
        setError(msg);
        setMessages((m) => m.map((x, i) => (i === m.length - 1 && x.role === "user" ? { ...x, failed: true } : x)));
      } finally {
        setSending(false);
        inputRef.current?.focus();
      }
    },
    [conversationId, sending],
  );

  const retryLast = () => {
    const last = [...messages].reverse().find((m) => m.role === "user");
    if (last) send(last.content, true);
  };

  const reset = () => {
    localStorage.removeItem(STORAGE_KEY);
    setConversationId(null);
    setMessages([]);
    setCustomer(null);
    setNeedsHuman(false);
    setError(null);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    send(input);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send(input);
    }
  };

  if (!open) {
    return (
      <button className="launcher" onClick={() => setOpen(true)} aria-label="Open chat assistant">
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden>
          <path fill="currentColor" d="M12 3C6.5 3 2 6.9 2 11.7c0 2.4 1.1 4.6 3 6.1L4 22l4.6-2.4c1.1.3 2.2.5 3.4.5 5.5 0 10-3.9 10-8.7S17.5 3 12 3Z" />
        </svg>
        <span>Chat with us</span>
      </button>
    );
  }

  const lastFailed = messages.length > 0 && messages[messages.length - 1].failed;

  return (
    <section className={`chat ${embedded ? "chat--embedded" : ""}`} aria-label={`${businessName} assistant`}>
      <header className="chat__header">
        <div className="chat__avatar" aria-hidden>{logo || "✿"}</div>
        <div className="chat__title">
          <strong>{businessName}</strong>
          <span className="chat__status">
            <i className={aiReady === false ? "dot dot--off" : "dot"} />
            {aiReady === false ? "Assistant offline" : customer ? `Chatting as ${customer.name}` : "AI assistant · replies instantly"}
          </span>
        </div>
        <button className="icon-btn" onClick={reset} title="Start a new conversation" aria-label="New conversation">
          ↺
        </button>
        {!embedded && (
          <button className="icon-btn" onClick={() => setOpen(false)} aria-label="Close chat">
            ✕
          </button>
        )}
      </header>

      <div className="chat__body" ref={listRef} aria-live="polite">
        <div className="msg msg--assistant">
          <div className="bubble">
            <RichText text={welcome} />
          </div>
        </div>

        {messages.map((m, i) => (
          <div key={i} className={`msg msg--${m.role} ${m.failed ? "msg--failed" : ""}`}>
            <div className="bubble">{m.role === "assistant" ? <RichText text={m.content} /> : m.content}</div>
            {m.actions?.map((a, j) => <ActionCard key={j} action={a} />)}
          </div>
        ))}

        {sending && (
          <div className="msg msg--assistant">
            <div className="bubble typing" aria-label="Assistant is typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}

        {messages.length === 0 && !sending && (
          <div className="chips">
            {suggestions.map((s) => (
              <button key={s} className="chip" onClick={() => send(s)} disabled={aiReady === false}>
                {s}
              </button>
            ))}
          </div>
        )}
      </div>

      {aiReady === false && (
        <div className="banner banner--warn">The AI isn't configured yet. Add an API key to backend/.env and restart the server.</div>
      )}
      {needsHuman && <div className="banner">A team member has been notified and will follow up.</div>}
      {error && (
        <div className="banner banner--error" role="alert">
          <span>{error}</span>
          {lastFailed && (
            <button onClick={retryLast} disabled={sending}>
              Retry
            </button>
          )}
        </div>
      )}

      <form className="chat__input" onSubmit={onSubmit}>
        <textarea
          ref={inputRef}
          rows={1}
          value={input}
          maxLength={MAX_CHARS}
          placeholder="Type your message…"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          aria-label="Message"
        />
        <button type="submit" className="send" disabled={!input.trim() || sending} aria-label="Send">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden>
            <path fill="currentColor" d="M3.4 20.4 21 12 3.4 3.6 3.4 10l12.6 2-12.6 2z" />
          </svg>
        </button>
      </form>
    </section>
  );
}

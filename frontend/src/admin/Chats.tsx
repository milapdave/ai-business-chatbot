import { useState } from "react";
import { ActionCard } from "../ActionCard";
import { RichText } from "../RichText";
import type { AdminProps } from "./AdminApp";
import { Customer, get, send } from "./api";
import { Empty, ErrorNote, PageHeader, Search, Tabs, useDebounced, useLoad } from "./ui";

type ChatRow = { id: string; customer: Customer | null; needs_human: boolean; handoff_reason: string; messages: number; preview: string; updated_at: string };

export function Chats({ query, refreshKey, go, sub }: AdminProps) {
  const [filter, setFilter] = useState<"all" | "followup">(query.get("followup") ? "followup" : "all");
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const list = useLoad<{ chats: ChatRow[] }>(() => get(`/chats?followup=${filter === "followup"}&q=${encodeURIComponent(dq)}`), [filter, dq, refreshKey]);
  const selected = sub || list.data?.chats[0]?.id || "";

  return (
    <>
      <PageHeader title="Chats" sub="Read what customers asked and how the assistant answered." />
      <div className="toolbar">
        <Tabs
          value={filter}
          onChange={setFilter}
          options={[
            ["all", "All chats"],
            ["followup", "Needs follow-up"],
          ]}
        />
        <Search value={q} onChange={setQ} placeholder="Search customer…" />
      </div>
      <ErrorNote error={list.error} />
      <div className="chats-layout">
        <section className="panel panel--flush chat-list">
          {!list.data ? (
            <div className="skeleton" />
          ) : list.data.chats.length === 0 ? (
            <Empty>{filter === "followup" ? "No one is waiting for a follow-up." : "No chats yet."}</Empty>
          ) : (
            list.data.chats.map((c) => (
              <button key={c.id} className={`chat-row ${c.id === selected ? "is-active" : ""}`} onClick={() => go(`chats/${c.id}`)}>
                <span className="chat-row__top">
                  <strong>{c.customer?.name ?? "Visitor"}</strong>
                  <time>{c.updated_at.slice(5)}</time>
                </span>
                {c.needs_human && <span className="badge badge--attention">Needs follow-up</span>}
                <span className="chat-row__preview">{c.preview}</span>
              </button>
            ))
          )}
        </section>
        <section className="panel transcript">{selected ? <Transcript id={selected} onResolved={list.reload} /> : <Empty>Select a chat.</Empty>}</section>
      </div>
    </>
  );
}

function Transcript({ id, onResolved }: { id: string; onResolved: () => void }) {
  const { data, error, reload } = useLoad<{ customer: Customer | null; needs_human: boolean; handoff_reason: string; messages: any[] }>(() => get(`/chats/${id}`), [id]);
  if (error) return <ErrorNote error={error} />;
  if (!data) return <div className="skeleton" />;

  const resolve = async () => {
    await send("POST", `/chats/${id}/resolve`);
    reload();
    onResolved();
  };

  return (
    <>
      <div className="transcript__head">
        <div>
          <strong>{data.customer?.name ?? "Visitor (no details shared)"}</strong>
          {data.customer && (
            <span className="muted">
              {" "}
              · <a href={`mailto:${data.customer.email}`}>{data.customer.email}</a> · <a href={`tel:${data.customer.phone}`}>{data.customer.phone}</a>
            </span>
          )}
        </div>
      </div>
      {data.needs_human && (
        <div className="note note--attention">
          <span>
            <strong>Customer asked for a person:</strong> {data.handoff_reason}
          </span>
          <button className="btn btn--sm" onClick={resolve}>
            Mark as handled
          </button>
        </div>
      )}
      <div className="transcript__body">
        {data.messages.map((m, i) => (
          <div key={i} className={`msg msg--${m.role}`}>
            <div className="bubble">{m.role === "assistant" ? <RichText text={m.content} /> : m.content}</div>
            {m.actions?.map((a: any, j: number) => <ActionCard key={j} action={a} />)}
            <time className="msg__time">{new Date(m.at + "Z").toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}</time>
          </div>
        ))}
      </div>
    </>
  );
}

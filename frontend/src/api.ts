const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";

export type Action = { tool: string; result: Record<string, any> };
export type ChatMessage = { role: "user" | "assistant"; content: string; actions?: Action[]; failed?: boolean };
export type Customer = { name: string; email: string } | null;

export type ChatResponse = {
  conversation_id: string;
  reply: string;
  actions: Action[];
  customer: Customer;
  needs_human: boolean;
};

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = "Please check your message and try again.";
    } catch {
      /* not JSON */
    }
    throw new ApiError(detail, res.status);
  }
  return res.json();
}

export type PublicConfig = {
  business_name: string;
  tagline: string;
  address: string;
  phone: string;
  hours: string;
  welcome_message: string;
  logo: string;
  hero_title: string;
  hero_text: string;
  highlights: [string, string][];
  suggestions: string[];
  demo_login: { email: string; password: string } | null;
};

export const api = {
  config: () => request<PublicConfig>("/api/config"),
  health: () => request<{ llm_configured: boolean; llm_detail: string; provider: string }>("/api/health"),
  send: (message: string, conversation_id: string | null) =>
    request<ChatResponse>("/api/chat", { method: "POST", body: JSON.stringify({ message, conversation_id }) }),
  history: (id: string) =>
    request<{ messages: ChatMessage[]; customer: Customer; needs_human: boolean }>(`/api/conversations/${encodeURIComponent(id)}/messages`),
};

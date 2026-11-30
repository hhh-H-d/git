import type { AgentStep, ChatHistoryMessage, ChatStreamEvent } from "../types";

const BASE = "/api";

function formatError(status: number, text: string): string {
  const raw = (text || "").trim();
  if (!raw) return `HTTP ${status}`;
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    const detail = parsed.detail;
    if (typeof detail === "string" && detail.trim()) return detail.trim();
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          typeof item === "object" && item && "msg" in item
            ? String((item as { msg: string }).msg)
            : String(item),
        )
        .join("; ");
    }
  } catch {
    /* keep raw */
  }
  return raw;
}

export async function api<T>(
  path: string,
  init?: RequestInit & { timeoutMs?: number },
): Promise<T> {
  const timeoutMs = init?.timeoutMs;
  const { timeoutMs: _drop, ...rest } = init || {};
  const controller = timeoutMs ? new AbortController() : null;
  const timer =
    timeoutMs && controller
      ? window.setTimeout(() => controller.abort(), timeoutMs)
      : undefined;
  try {
    const res = await fetch(`${BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(rest.headers || {}),
      },
      ...rest,
      signal: controller?.signal,
    });
    if (!res.ok) {
      const text = await res.text();
      throw new Error(formatError(res.status, text));
    }
    return res.json() as Promise<T>;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error(`请求超时（${Math.round((timeoutMs || 0) / 1000)}s），请检查 MCP URL 与网络`);
    }
    throw err;
  } finally {
    if (timer) window.clearTimeout(timer);
  }
}

function parseSseBlock(block: string): { event: string; data: string } | null {
  const lines = block.split("\n");
  let event = "message";
  const dataLines: string[] = [];
  for (const line of lines) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return null;
  return { event, data: dataLines.join("\n") };
}

const STREAM_KINDS = new Set([
  "start",
  "step",
  "token",
  "process_delta",
  "thinking_delta",
  "thinking_done",
  "done",
  "error",
  "interrupted",
]);

export async function streamChat(
  agentId: string,
  message: string,
  workspace: string,
  handlers: {
    onStreamEvent: (event: ChatStreamEvent) => void;
    onResult: (payload: Record<string, unknown>) => void;
    onError: (detail: string) => void;
    onDone?: () => void;
  },
  signal?: AbortSignal,
  history?: ChatHistoryMessage[],
): Promise<void> {
  const res = await fetch(`${BASE}/agents/${encodeURIComponent(agentId)}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, workspace, history: history ?? [] }),
    signal,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(formatError(res.status, text));
  }
  if (!res.body) throw new Error("流式响应不可用");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let gotDone = false;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const part of parts) {
        const parsed = parseSseBlock(part.trim());
        if (!parsed) continue;
        let data: Record<string, unknown> = {};
        try {
          data = JSON.parse(parsed.data) as Record<string, unknown>;
        } catch {
          continue;
        }

        if (STREAM_KINDS.has(parsed.event)) {
          const payload = (data.payload as Record<string, unknown> | undefined) || {};
          const event = { event: parsed.event, ...payload, ...data } as ChatStreamEvent;
          if (parsed.event === "error") {
            handlers.onError(String(event.message || data.detail || "未知错误"));
            continue;
          }
          handlers.onStreamEvent(event);
          if (parsed.event === "done") {
            gotDone = true;
            if (event.message || (event.steps && event.steps.length > 0)) {
              handlers.onResult({
                message: event.message,
                steps: event.steps,
                status: event.status,
              });
            }
          }
          continue;
        }

        if (parsed.event === "result") {
          gotDone = true;
          handlers.onResult(data);
        } else if (parsed.event === "error") {
          handlers.onError(String(data.detail || data.message || "未知错误"));
        }
      }
    }
  } catch (err) {
    if (signal?.aborted) return;
    throw err;
  }

  if (!gotDone) handlers.onDone?.();
}

export type { AgentStep, ChatHistoryMessage, ChatStreamEvent };

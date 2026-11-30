/** 对话会话本地持久化：按 Agent 隔离，切换路由/Agent 不丢消息。 */

import type { AgentStep } from "../types";

export interface PersistedChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  agentName?: string;
  pending?: boolean;
  stopped?: boolean;
  steps?: AgentStep[];
}

export interface ChatSession {
  workspace: string;
  messages: PersistedChatMessage[];
  updatedAt: number;
}

export type ChatSessionMap = Record<string, ChatSession>;

const STORAGE_KEY = "secops.chat.sessions.v1";
const MAX_MESSAGES_PER_AGENT = 200;

function uid() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function createEmptySession(): ChatSession {
  return {
    workspace: `chat-${uid()}`,
    messages: [],
    updatedAt: Date.now(),
  };
}

function sanitizeMessage(m: PersistedChatMessage): PersistedChatMessage {
  return {
    id: m.id || uid(),
    role: m.role,
    content: typeof m.content === "string" ? m.content : "",
    agentName: m.agentName,
    // 恢复时不应仍处于 pending 流式状态
    pending: false,
    stopped: Boolean(m.stopped || m.pending),
    steps: Array.isArray(m.steps)
      ? m.steps.map((s) => ({ ...s, streaming: false }))
      : undefined,
  };
}

export function loadChatSessions(): ChatSessionMap {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as ChatSessionMap;
    if (!parsed || typeof parsed !== "object") return {};
    const out: ChatSessionMap = {};
    for (const [agentId, session] of Object.entries(parsed)) {
      if (!agentId || !session || typeof session !== "object") continue;
      const messages = Array.isArray(session.messages)
        ? session.messages.map(sanitizeMessage).slice(-MAX_MESSAGES_PER_AGENT)
        : [];
      out[agentId] = {
        workspace:
          typeof session.workspace === "string" && session.workspace
            ? session.workspace
            : `chat-${uid()}`,
        messages,
        updatedAt: typeof session.updatedAt === "number" ? session.updatedAt : Date.now(),
      };
    }
    return out;
  } catch {
    return {};
  }
}

export function saveChatSessions(map: ChatSessionMap): void {
  try {
    const slim: ChatSessionMap = {};
    for (const [agentId, session] of Object.entries(map)) {
      slim[agentId] = {
        workspace: session.workspace,
        messages: session.messages
          .filter((m) => m.role === "user" || m.role === "assistant" || m.role === "system")
          .map((m) => ({
            ...m,
            pending: false,
            steps: m.steps?.map((s) => ({ ...s, streaming: false })),
          }))
          .slice(-MAX_MESSAGES_PER_AGENT),
        updatedAt: session.updatedAt || Date.now(),
      };
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(slim));
  } catch {
    // quota / private mode — ignore
  }
}

export function upsertSession(
  map: ChatSessionMap,
  agentId: string,
  patch: Partial<ChatSession>,
): ChatSessionMap {
  const prev = map[agentId] || createEmptySession();
  return {
    ...map,
    [agentId]: {
      workspace: patch.workspace ?? prev.workspace,
      messages: patch.messages ?? prev.messages,
      updatedAt: Date.now(),
    },
  };
}

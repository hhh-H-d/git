import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { PaperPlaneRight, Plus } from "@phosphor-icons/react";
import { api, streamChat } from "../api/client";
import { AgentStepTimeline } from "../components/AgentStepTimeline";
import { MarkdownReport } from "../components/MarkdownReport";
import {
  createEmptySession,
  loadChatSessions,
  saveChatSessions,
  upsertSession,
  type ChatSessionMap,
  type PersistedChatMessage,
} from "../lib/chatSessions";
import type { AgentStep, AgentSummary, ChatHistoryMessage, ChatStreamEvent } from "../types";

interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  agentName?: string;
  pending?: boolean;
  stopped?: boolean;
  steps?: AgentStep[];
}

function uid() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/** 切换会话前把进行中的回复收尾，避免恢复后仍显示「生成中」。 */
function settleMessages(list: ChatMessage[]): ChatMessage[] {
  return list.map((m) =>
    m.pending
      ? {
          ...m,
          pending: false,
          stopped: true,
          content: m.content || "（已中断：会话已切换）",
          steps: m.steps?.map((s) => ({ ...s, streaming: false })),
        }
      : m,
  );
}

const TOOL_STEP_TYPES = new Set(["tool_call", "tool_result", "subagent"]);

function countToolSteps(steps: AgentStep[]): number {
  return steps.filter((s) => TOOL_STEP_TYPES.has(s.type)).length;
}

/** 合并流式 steps 与 done/result 中的 steps，避免空 payload 覆盖已展示的工具链。 */
function mergeTraceSteps(streamed: AgentStep[], incoming: AgentStep[]): AgentStep[] {
  const streamedTools = countToolSteps(streamed);
  const incomingTools = countToolSteps(incoming);
  let base: AgentStep[];
  if (incomingTools > 0 && incomingTools >= streamedTools) {
    base = incoming;
  } else if (streamedTools > incomingTools) {
    base = streamed;
  } else if (incoming.length >= streamed.length) {
    base = incoming.length ? incoming : streamed;
  } else {
    base = streamed;
  }

  const hasIncomingThinking = incoming.some((step) => step.type === "thinking");
  const streamedThinking = streamed.find((step) => step.type === "thinking");
  if (!hasIncomingThinking && streamedThinking?.content) {
    base = [{ ...streamedThinking, streaming: false }, ...base];
  }

  return base.map((step) =>
    step.type === "text" && step.streaming ? { ...step, streaming: false } : step,
  );
}

const DEFAULT_PROMPTS = [
  "帮我梳理一次授权域名的资产测绘流程",
  "说明 recon / scan 两个子 Agent 怎么协作",
  "对 example.com 做安全运营扫描该怎么写任务",
];

/** 各 Agent 空会话页的快捷提示模板（按 agent id / tags 匹配）。 */
const AGENT_PROMPTS: Record<string, string[]> = {
  网络安全运营经理: DEFAULT_PROMPTS,
  漏洞扫描Agent: [
    "用 fscan 扫描 10.0.0.0/24，禁用弱口令爆破",
    "说明 fscan_scan 与 fscan_scan_file 分别什么时候用",
    "对几个 Web URL 做 full POC 扫描并汇总命中",
  ],
  资产侦查Agent: [
    "测绘 sctbc.net 的互联网暴露面并输出侦查简报",
    "统计 sctbc.net 开放端口、标题与高优先级 URL",
    "说明本 Agent 的授权范围与 internet_asset_discovery 能力",
  ],
};

const AGENT_GREETINGS: Record<string, string> = {
  网络安全运营经理: "可以直接提问，或委派资产侦查与漏洞扫描。",
  漏洞扫描Agent: "可直接下发 fscan 扫描任务，或询问参数与命中解读。",
  资产侦查Agent: "可发起 sctbc.net 资产测绘，或询问侦查简报怎么写。",
};

function promptsForAgent(agent: AgentSummary | null): string[] {
  if (!agent) return DEFAULT_PROMPTS;
  if (AGENT_PROMPTS[agent.id]) return AGENT_PROMPTS[agent.id];
  if (agent.tags.includes("scan")) return AGENT_PROMPTS["漏洞扫描Agent"];
  if (agent.tags.includes("recon")) return AGENT_PROMPTS["资产侦查Agent"];
  if (agent.tags.includes("ops") || agent.tags.includes("supervisor")) {
    return AGENT_PROMPTS["网络安全运营经理"];
  }
  return DEFAULT_PROMPTS;
}

function greetingForAgent(agent: AgentSummary | null): string {
  if (!agent) return "选择左侧 Agent 开始对话。";
  if (AGENT_GREETINGS[agent.id]) return AGENT_GREETINGS[agent.id];
  if (agent.tags.includes("scan")) return AGENT_GREETINGS["漏洞扫描Agent"];
  if (agent.tags.includes("recon")) return AGENT_GREETINGS["资产侦查Agent"];
  if (agent.tags.includes("ops") || agent.tags.includes("supervisor")) {
    return AGENT_GREETINGS["网络安全运营经理"];
  }
  return agent.description || "可以直接提问开始对话。";
}

export function ChatPage() {
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [agentId, setAgentId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const listRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const stopRequestedRef = useRef(false);
  const sessionsRef = useRef<ChatSessionMap>(loadChatSessions());
  const sessionWorkspaceRef = useRef(`chat-${uid()}`);
  const agentIdRef = useRef(agentId);
  const messagesRef = useRef(messages);

  useEffect(() => {
    agentIdRef.current = agentId;
  }, [agentId]);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  const persistAgentSession = useCallback(
    (id: string, nextMessages: ChatMessage[], workspace?: string) => {
      if (!id) return;
      const next = upsertSession(sessionsRef.current, id, {
        workspace: workspace ?? sessionWorkspaceRef.current,
        messages: nextMessages as PersistedChatMessage[],
      });
      sessionsRef.current = next;
      saveChatSessions(next);
    },
    [],
  );

  const applyAgentSession = useCallback((id: string) => {
    const existing = sessionsRef.current[id];
    const session = existing || createEmptySession();
    if (!existing) {
      sessionsRef.current = upsertSession(sessionsRef.current, id, session);
      saveChatSessions(sessionsRef.current);
    }
    sessionWorkspaceRef.current = session.workspace;
    setAgentId(id);
    setMessages(session.messages as ChatMessage[]);
    setError("");
  }, []);

  const selectAgent = useCallback(
    (nextId: string) => {
      if (!nextId || nextId === agentIdRef.current) return;

      stopRequestedRef.current = true;
      abortRef.current?.abort();
      abortRef.current = null;
      setLoading(false);

      const currentId = agentIdRef.current;
      if (currentId) {
        persistAgentSession(currentId, settleMessages(messagesRef.current));
      }

      stopRequestedRef.current = false;
      applyAgentSession(nextId);
      textareaRef.current?.focus();
    },
    [applyAgentSession, persistAgentSession],
  );

  useEffect(() => {
    void api<AgentSummary[]>("/agents")
      .then((list) => {
        setAgents(list);
        const preferred =
          list.find((a) => a.id === "网络安全运营经理") ||
          list.find((a) => !a.is_subagent) ||
          list[0];
        if (preferred) applyAgentSession(preferred.id);
      })
      .catch((err: Error) => setError(err.message));
  }, [applyAgentSession]);

  // 消息变更时自动落盘，离开页面 / 刷新也不丢
  useEffect(() => {
    if (!agentId) return;
    const timer = window.setTimeout(() => {
      persistAgentSession(agentId, messages);
    }, 150);
    return () => window.clearTimeout(timer);
  }, [agentId, messages, persistAgentSession]);

  // 卸载前再存一次（切到设置/工具库等路由）
  useEffect(() => {
    return () => {
      const id = agentIdRef.current;
      if (id) persistAgentSession(id, settleMessages(messagesRef.current));
    };
  }, [persistAgentSession]);

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const current = useMemo(
    () => agents.find((a) => a.id === agentId) || null,
    [agents, agentId],
  );

  const supervisors = agents.filter((a) => !a.is_subagent);
  const subs = agents.filter((a) => a.is_subagent);
  const emptyPrompts = useMemo(() => promptsForAgent(current), [current]);
  const emptyGreeting = useMemo(() => greetingForAgent(current), [current]);

  const handleStreamEvent = (pendingId: string, event: ChatStreamEvent) => {
    if (event.event === "thinking_delta" && event.content) {
      setMessages((prev) =>
        prev.map((m) => {
          if (m.id !== pendingId) return m;
          const steps = [...(m.steps ?? [])];
          const last = steps[steps.length - 1];
          if (last?.type === "thinking" && last.streaming) {
            steps[steps.length - 1] = { ...last, content: `${last.content || ""}${event.content}` };
          } else {
            steps.push({ type: "thinking", content: event.content, streaming: true });
          }
          return { ...m, steps };
        }),
      );
      return;
    }

    if (event.event === "thinking_done") {
      setMessages((prev) =>
        prev.map((m) => {
          if (m.id !== pendingId) return m;
          const steps = [...(m.steps ?? [])];
          const last = steps[steps.length - 1];
          if (last?.type === "thinking" && last.streaming) {
            steps[steps.length - 1] = { ...last, streaming: false };
          }
          return { ...m, steps };
        }),
      );
      return;
    }

    if (event.event === "process_delta" && event.content) {
      setMessages((prev) =>
        prev.map((m) => {
          if (m.id !== pendingId) return m;
          const steps = [...(m.steps ?? [])];
          const last = steps[steps.length - 1];
          if (last?.type === "text" && last.streaming) {
            steps[steps.length - 1] = {
              ...last,
              content: `${last.content || ""}${event.content}`,
            };
          } else {
            steps.push({ type: "text", content: event.content, streaming: true });
          }
          return { ...m, steps };
        }),
      );
      return;
    }

    if (event.event === "step" && event.step) {
      setMessages((prev) =>
        prev.map((m) => {
          if (m.id !== pendingId) return m;
          const steps = [...(m.steps ?? [])];
          if (event.step!.type === "thinking") {
            const last = steps[steps.length - 1];
            if (last?.type === "thinking") {
              steps[steps.length - 1] = {
                ...last,
                content: event.step!.content || last.content,
                streaming: false,
              };
            } else {
              steps.push({ ...event.step!, streaming: false });
            }
            return { ...m, steps };
          }
          if (event.step!.type === "text") {
            const last = steps[steps.length - 1];
            if (last?.type === "text" && last.streaming) {
              steps[steps.length - 1] = { ...event.step!, streaming: false };
              return { ...m, steps };
            }
          }
          const last = steps[steps.length - 1];
          if (last?.type === "thinking" && last.streaming) {
            steps[steps.length - 1] = { ...last, streaming: false };
          }
          if (last?.type === "text" && last.streaming) {
            steps[steps.length - 1] = { ...last, streaming: false };
          }
          return { ...m, steps: [...steps, event.step!] };
        }),
      );
      return;
    }

    if (event.event === "token" && event.content) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId ? { ...m, content: `${m.content || ""}${event.content}` } : m,
        ),
      );
    }
  };

  const stopGeneration = () => {
    if (!loading) return;
    stopRequestedRef.current = true;
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    setMessages((prev) =>
      prev.map((m) => {
        if (!m.pending) return m;
        const steps = (m.steps ?? []).map((step) =>
          (step.type === "thinking" || step.type === "text") && step.streaming
            ? { ...step, streaming: false }
            : step,
        );
        const hasPartial = Boolean(m.content || steps.length);
        return {
          ...m,
          pending: false,
          stopped: true,
          steps,
          content: m.content || (hasPartial ? m.content : "（已停止生成）"),
        };
      }),
    );
    textareaRef.current?.focus();
  };

  const buildHistory = (prior: ChatMessage[]): ChatHistoryMessage[] =>
    prior
      .filter((m) => (m.role === "user" || m.role === "assistant") && !m.pending && m.content.trim())
      .map((m) => ({ role: m.role as "user" | "assistant", content: m.content }));

  const send = async (text?: string) => {
    const content = (text ?? input).trim();
    if (!content || !agentId || loading) return;
    const history = buildHistory(messages);
    setError("");
    setInput("");
    stopRequestedRef.current = false;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const userMsg: ChatMessage = { id: uid(), role: "user", content };
    const pendingId = uid();
    setMessages((prev) => [
      ...prev,
      userMsg,
      {
        id: pendingId,
        role: "assistant",
        content: "",
        agentName: current?.name,
        pending: true,
        steps: [],
      },
    ]);
    setLoading(true);

    try {
      await streamChat(
        agentId,
        content,
        sessionWorkspaceRef.current,
        {
          onStreamEvent: (event) => handleStreamEvent(pendingId, event),
          onResult: (payload) => {
            if (stopRequestedRef.current) return;
            const finalText = String(payload.message || "");
            const incoming = (payload.steps as AgentStep[] | undefined) ?? [];
            setMessages((prev) =>
              prev.map((m) => {
                if (m.id !== pendingId) return m;
                const steps = mergeTraceSteps(m.steps ?? [], incoming);
                return {
                  ...m,
                  pending: false,
                  content: finalText || m.content || "(空回复)",
                  steps,
                };
              }),
            );
          },
          onError: (detail) => {
            if (stopRequestedRef.current) return;
            setMessages((prev) => prev.filter((m) => m.id !== pendingId));
            setError(detail);
          },
        },
        controller.signal,
        history,
      );

      if (stopRequestedRef.current) return;

      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId
            ? {
                ...m,
                pending: false,
                content: m.content || "(空回复)",
              }
            : m,
        ),
      );
    } catch (err) {
      if (stopRequestedRef.current || controller.signal.aborted) return;
      setMessages((prev) => prev.filter((m) => m.id !== pendingId));
      setError((err as Error).message);
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setLoading(false);
      textareaRef.current?.focus();
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void send();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send();
    }
  };

  const clearChat = () => {
    stopRequestedRef.current = true;
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    const empty = createEmptySession();
    sessionWorkspaceRef.current = empty.workspace;
    setMessages([]);
    setError("");
    if (agentId) {
      sessionsRef.current = upsertSession(sessionsRef.current, agentId, empty);
      saveChatSessions(sessionsRef.current);
    }
    stopRequestedRef.current = false;
    textareaRef.current?.focus();
  };

  return (
    <div className="page chat-page">
      <div className="chat-layout">
        <aside className="chat-sidebar">
          <div className="chat-sidebar-head">
            <h2>选择 Agent</h2>
            <p>对话会调用 Markdown 定义的智能体</p>
          </div>
          <div className="chat-agent-list">
            {supervisors.map((a) => (
              <button
                key={a.id}
                type="button"
                className={`chat-agent-item ${agentId === a.id ? "active" : ""}`}
                onClick={() => selectAgent(a.id)}
              >
                <div className="name">{a.name}</div>
                <div className="desc">{a.description || "编排主 Agent"}</div>
                <div className="meta">
                  {a.subagent_details.length
                    ? `${a.subagent_details.length} 个子 Agent`
                    : "standalone"}
                </div>
              </button>
            ))}
            {subs.length ? (
              <>
                <div
                  className="mono"
                  style={{
                    fontSize: 11,
                    color: "var(--ink-mute)",
                    padding: "8px 4px 2px",
                  }}
                >
                  子智能体
                </div>
                {subs.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    className={`chat-agent-item ${agentId === a.id ? "active" : ""}`}
                    onClick={() => selectAgent(a.id)}
                  >
                    <div className="name">{a.name}</div>
                    <div className="desc">{a.description || a.delegate_tool_name || ""}</div>
                    <div className="meta">{a.delegate_tool_name || "subagent"}</div>
                  </button>
                ))}
              </>
            ) : null}
          </div>
        </aside>

        <section className="chat-main">
          <header className="chat-main-head">
            <div>
              <h1>{current?.name || "Agent 对话"}</h1>
              <p>{current?.description || "选择左侧 Agent 开始对话"}</p>
            </div>
            <div className="btn-row">
              <button type="button" className="btn ghost" onClick={clearChat}>
                <Plus size={14} />
                新对话
              </button>
            </div>
          </header>

          {error ? <div className="chat-error">{error}</div> : null}

          <div className="chat-messages" ref={listRef}>
            {!messages.length ? (
              <div className="chat-empty">
                <h2>你好，我是 {current?.name || "SecOps Agent"}</h2>
                <p>{emptyGreeting}</p>
                <div className="chat-prompts">
                  {emptyPrompts.map((p) => (
                    <button
                      key={p}
                      type="button"
                      className="chat-prompt"
                      onClick={() => void send(p)}
                      disabled={loading || !agentId}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`chat-bubble-row ${m.role}`}>
                  <div className="chat-avatar">
                    {m.role === "user" ? "你" : (m.agentName || "A").slice(0, 1)}
                  </div>
                  <div className="chat-bubble">
                    <div className="chat-bubble-meta">
                      <span>{m.role === "user" ? "你" : m.agentName || "Agent"}</span>
                      {m.pending ? <span>生成中</span> : null}
                      {m.stopped ? <span>已停止</span> : null}
                    </div>

                    {m.role === "assistant" && (m.steps?.length || m.pending) ? (
                      <AgentStepTimeline steps={m.steps ?? []} live={!!m.pending} defaultCollapsed />
                    ) : null}

                    {m.pending && !m.content && !m.steps?.length ? (
                      <div className="typing" aria-label="生成中">
                        <span />
                        <span />
                        <span />
                      </div>
                    ) : m.role === "assistant" ? (
                      m.content ? (
                        <MarkdownReport content={m.content} />
                      ) : m.pending ? (
                        <div className="chat-stream-placeholder">等待回复…</div>
                      ) : null
                    ) : (
                      <div style={{ whiteSpace: "pre-wrap" }}>{m.content}</div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form className="chat-composer" onSubmit={onSubmit}>
            <div className="chat-composer-box">
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={onKeyDown}
                placeholder="输入消息，Enter 发送，Shift+Enter 换行"
                disabled={loading || !agentId}
                rows={2}
              />
              <button
                className={loading ? "btn danger" : "btn"}
                type={loading ? "button" : "submit"}
                disabled={loading ? false : !input.trim() || !agentId}
                onClick={loading ? () => stopGeneration() : undefined}
              >
                {loading ? (
                  <>停止生成</>
                ) : (
                  <>
                    <PaperPlaneRight size={16} weight="fill" />
                    发送
                  </>
                )}
              </button>
            </div>
            <div className="chat-composer-hint">
              当前 Agent：{current?.name || "-"} · 切换 Agent / 离开页面会自动保留各自会话 · 「新对话」仅清空当前
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}

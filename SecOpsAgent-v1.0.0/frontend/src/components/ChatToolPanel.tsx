import { useMemo, useState } from "react";
import {
  CaretDown,
  CaretRight,
  CheckCircle,
  CircleNotch,
  Prohibit,
  Wrench,
} from "@phosphor-icons/react";

export interface ChatToolStep {
  id: string;
  name: string;
  status: "planned" | "running" | "succeeded" | "failed";
  input?: string;
  output?: string;
}

const STATUS_RANK: Record<ChatToolStep["status"], number> = {
  planned: 0,
  running: 1,
  succeeded: 2,
  failed: 3,
};

export function mergeToolStep(existing: ChatToolStep, incoming: ChatToolStep): ChatToolStep {
  const status =
    STATUS_RANK[incoming.status] >= STATUS_RANK[existing.status]
      ? incoming.status
      : existing.status;
  return {
    id: incoming.id || existing.id,
    name: incoming.name || existing.name,
    status,
    input: incoming.input ?? existing.input,
    output: incoming.output ?? existing.output,
  };
}

function findToolIndex(tools: ChatToolStep[], step: ChatToolStep): number {
  if (step.id) {
    const byId = tools.findIndex((t) => t.id === step.id);
    if (byId >= 0) return byId;
  }
  if (step.status !== "planned") {
    return tools.findIndex(
      (t) =>
        t.name === step.name && (t.status === "planned" || t.status === "running"),
    );
  }
  if (step.id) {
    return tools.findIndex((t) => t.id === step.id);
  }
  return -1;
}

export function upsertTool(tools: ChatToolStep[], step: ChatToolStep): ChatToolStep[] {
  const idx = findToolIndex(tools, step);
  if (idx >= 0) {
    const next = [...tools];
    next[idx] = mergeToolStep(tools[idx], step);
    return next;
  }
  return [...tools, step];
}

export function applyToolEvent(
  tools: ChatToolStep[],
  event: {
    id: string;
    name: string;
    status: ChatToolStep["status"];
    content: string;
  },
): ChatToolStep[] {
  const step: ChatToolStep = {
    id: event.id,
    name: event.name,
    status: event.status,
  };
  if (event.status === "planned" || event.status === "running") {
    step.input = event.content;
  }
  if (event.status === "succeeded" || event.status === "failed") {
    step.output = event.content;
  }
  return upsertTool(tools, step);
}

function formatPayload(raw?: string): string {
  const text = (raw || "").trim();
  if (!text) return "";
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

function statusMeta(status: ChatToolStep["status"]) {
  if (status === "running") {
    return { label: "执行中", icon: CircleNotch, spin: true, tone: "running" as const };
  }
  if (status === "succeeded") {
    return { label: "完成", icon: CheckCircle, spin: false, tone: "done" as const };
  }
  if (status === "failed") {
    return { label: "失败", icon: Prohibit, spin: false, tone: "error" as const };
  }
  return { label: "计划调用", icon: Wrench, spin: false, tone: "pending" as const };
}

function bubbleSummary(tools: ChatToolStep[]) {
  const running = tools.filter((t) => t.status === "running").length;
  const done = tools.filter((t) => t.status === "succeeded").length;
  const failed = tools.filter((t) => t.status === "failed").length;
  const pending = tools.filter((t) => t.status === "planned").length;
  const parts: string[] = [`${tools.length} 个调用`];
  if (running) parts.push(`${running} 执行中`);
  else if (pending) parts.push(`${pending} 待执行`);
  if (done) parts.push(`${done} 完成`);
  if (failed) parts.push(`${failed} 失败`);
  return parts.join(" · ");
}

function CodexToolItem({ tool, index }: { tool: ChatToolStep; index: number }) {
  const meta = statusMeta(tool.status);
  const StatusIcon = meta.icon;
  const inputText = useMemo(() => formatPayload(tool.input), [tool.input]);
  const outputText = useMemo(() => formatPayload(tool.output), [tool.output]);

  return (
    <div className={`codex-tool-item codex-tool-${meta.tone}`}>
      <div className="codex-tool-item-head">
        <span className="codex-tool-index">{index + 1}</span>
        <StatusIcon
          size={14}
          className={meta.spin ? "spin" : ""}
          weight={meta.tone === "done" ? "fill" : "regular"}
        />
        <span className="codex-tool-fn">tool</span>
        <span className="codex-tool-name" title={tool.name}>
          {tool.name}
        </span>
        <span className={`codex-tool-badge ${meta.tone}`}>{meta.label}</span>
      </div>

      {inputText || outputText || tool.status === "running" ? (
        <div className="codex-tool-item-body">
          {inputText ? (
            <div className="codex-tool-pane">
              <div className="codex-tool-pane-head">Arguments</div>
              <pre>{inputText}</pre>
            </div>
          ) : null}
          {outputText ? (
            <div className="codex-tool-pane">
              <div className="codex-tool-pane-head">Output</div>
              <pre>{outputText}</pre>
            </div>
          ) : null}
          {!inputText && !outputText && tool.status === "running" ? (
            <div className="codex-tool-empty">正在执行…</div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export function ChatToolPanel({ tools }: { tools: ChatToolStep[] }) {
  const [open, setOpen] = useState(false);
  const summary = useMemo(() => bubbleSummary(tools), [tools]);

  if (!tools.length) return null;

  return (
    <div className="codex-tools-bubble">
      <button
        type="button"
        className="codex-tools-bubble-toggle"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? <CaretDown size={14} /> : <CaretRight size={14} />}
        <Wrench size={14} />
        <span className="codex-tools-bubble-title">Tool calls</span>
        <span className="codex-tools-bubble-meta">{summary}</span>
      </button>

      {open ? (
        <div className="codex-tools-bubble-body">
          {tools.map((tool, index) => (
            <CodexToolItem key={tool.id || `${tool.name}-${index}`} tool={tool} index={index} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

import { useMemo, useState } from "react";
import {
  Brain,
  CaretDown,
  CaretRight,
  CircleNotch,
  GitBranch,
  NotePencil,
  CheckCircle,
  Prohibit,
  Wrench,
} from "@phosphor-icons/react";
import type { AgentStep } from "../types";

interface AgentStepTimelineProps {
  steps: AgentStep[];
  live?: boolean;
  defaultCollapsed?: boolean;
}

function formatArgs(args: Record<string, unknown> | undefined): string {
  if (!args || !Object.keys(args).length) return "";
  try {
    const text = JSON.stringify(args, null, 2);
    return text.length > 600 ? `${text.slice(0, 600)}\n…` : text;
  } catch {
    return String(args);
  }
}

function LiveBadge({ label, tone = "accent" }: { label: string; tone?: "accent" | "thinking" }) {
  return <span className={`step-live-badge ${tone}`}>{label}</span>;
}

function StepRow({ step, depth = 0, live = false }: { step: AgentStep; depth?: number; live?: boolean }) {
  if (step.type === "thinking") {
    return (
      <details className="agent-step thinking" open={!!step.streaming}>
        <summary className="step-summary-row">
          <span className="step-icon-badge thinking">
            <Brain size={14} weight="duotone" />
          </span>
          <span className="step-label">Thinking</span>
          {step.streaming ? <LiveBadge label="进行中" tone="thinking" /> : null}
          <CaretDown size={12} className="step-caret" aria-hidden />
        </summary>
        <pre className="step-body thinking-body">{step.content}</pre>
      </details>
    );
  }

  if (step.type === "tool_call") {
    const argsText = formatArgs(step.args);
    const isDelegate = step.tool?.startsWith("delegate_");
    return (
      <div className="agent-step tool-call" style={{ marginLeft: depth * 12 }}>
        <div className="step-head">
          <span className="step-icon-badge tool">
            {live ? (
              <CircleNotch size={14} className="spin" weight="bold" />
            ) : isDelegate ? (
              <GitBranch size={14} weight="bold" />
            ) : (
              <Wrench size={14} weight="bold" />
            )}
          </span>
          <span className="step-label">{isDelegate ? "委派子 Agent" : "调用工具"}</span>
          <code className="step-tool-name">{step.tool}</code>
          {live ? <LiveBadge label="执行中" /> : null}
        </div>
        {argsText ? <pre className="step-body tool-args">{argsText}</pre> : null}
      </div>
    );
  }

  if (step.type === "tool_result") {
    const failed = step.status === "error";
    const body = step.content?.trim() || "（无返回内容）";
    return (
      <details
        className={`agent-step tool-result ${failed ? "tool-result-error" : ""}`}
        style={{ marginLeft: depth * 12 }}
        open={failed}
      >
        <summary className="step-summary-row">
          <span className={`step-icon-badge ${failed ? "error" : "success"}`}>
            {failed ? <Prohibit size={14} weight="bold" /> : <CheckCircle size={14} weight="fill" />}
          </span>
          <span className="step-label">{failed ? "工具失败" : "工具返回"}</span>
          <code className="step-tool-name">{step.tool}</code>
          <CaretDown size={12} className="step-caret" aria-hidden />
        </summary>
        <pre className="step-body tool-args">{body}</pre>
      </details>
    );
  }

  if (step.type === "subagent") {
    const nestedCount = step.steps?.length ?? 0;
    return (
      <details className="agent-step subagent" style={{ marginLeft: depth * 12 }} open>
        <summary className="step-summary-row">
          <span className="step-icon-badge subagent">
            <GitBranch size={14} weight="bold" />
          </span>
          <span className="step-label">子智能体</span>
          <code className="step-tool-name">{step.tool}</code>
          {nestedCount ? <span className="step-muted-tag">{nestedCount} 步</span> : null}
          <CaretDown size={12} className="step-caret" aria-hidden />
        </summary>
        {step.content ? <p className="step-summary">{step.content}</p> : null}
        {step.steps?.length ? (
          <div className="step-children">
            {step.steps.map((child, idx) => (
              <StepRow key={`${step.tool}-${idx}`} step={child} depth={depth + 1} live={live} />
            ))}
          </div>
        ) : null}
      </details>
    );
  }

  if (step.type === "text" && step.content) {
    return (
      <div className="agent-step text" style={{ marginLeft: depth * 12 }}>
        <div className="step-head">
          <span className="step-icon-badge text">
            <NotePencil size={14} weight="bold" />
          </span>
          <span className="step-label">执行说明</span>
          {step.streaming ? <LiveBadge label="输出中" /> : null}
        </div>
        <pre className="step-body text-body">{step.content}</pre>
      </div>
    );
  }

  return null;
}

export function AgentStepTimeline({
  steps,
  live = false,
  defaultCollapsed = true,
}: AgentStepTimelineProps) {
  const [open, setOpen] = useState(!defaultCollapsed || live);
  const summary = useMemo(() => {
    const calls = steps.filter((s) => s.type === "tool_call").length;
    const results = steps.filter((s) => s.type === "tool_result").length;
    const subagents = steps.filter((s) => s.type === "subagent").length;
    const failed = steps.filter((s) => s.type === "tool_result" && s.status === "error").length;
    const texts = steps.filter((s) => s.type === "text").length;
    const parts = [`${steps.length} 步`];
    if (texts) parts.push(`${texts} 段说明`);
    if (subagents) parts.push(`${subagents} 个子 Agent`);
    if (calls) parts.push(`${calls} 次调用`);
    if (results) parts.push(`${results} 次返回`);
    if (failed) parts.push(`${failed} 失败`);
    return parts.join(" · ");
  }, [steps]);

  if (!steps.length) return null;

  return (
    <div className="agent-step-timeline">
      <button type="button" className="timeline-toggle" onClick={() => setOpen((v) => !v)}>
        {open ? <CaretDown size={14} /> : <CaretRight size={14} />}
        <span>执行过程</span>
        <span className="timeline-meta">{summary}</span>
        {live ? <LiveBadge label="执行中" /> : null}
      </button>
      {open ? (
        <div className="timeline-body">
          {steps.map((step, idx) => (
            <StepRow
              key={`${step.type}-${step.tool || ""}-${idx}`}
              step={step}
              live={live && idx === steps.length - 1 && step.type === "tool_call"}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

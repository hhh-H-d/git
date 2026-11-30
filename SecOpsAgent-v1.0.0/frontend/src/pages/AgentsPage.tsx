import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { AgentSummary } from "../types";

export function AgentsPage() {
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    void api<AgentSummary[]>("/agents")
      .then(setAgents)
      .catch((err: Error) => setError(err.message));
  }, []);

  const supervisors = agents.filter((a) => !a.is_subagent);
  const subs = agents.filter((a) => a.is_subagent);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Agent 名册</h1>
          <p>来自 agents/*.md 的声明式定义，含子智能体委派关系。</p>
        </div>
      </div>

      {error ? (
        <div className="panel" style={{ marginBottom: 16 }}>
          <div className="panel-body" style={{ color: "var(--accent)" }}>
            {error}
          </div>
        </div>
      ) : null}

      <h2
        className="mono"
        style={{ fontSize: 12, color: "var(--ink-mute)", marginBottom: 12 }}
      >
        [ 编排 ]
      </h2>
      <div className="agent-grid" style={{ marginBottom: 28 }}>
        {supervisors.map((agent) => (
          <article className="agent-card" key={agent.id}>
            <h3>{agent.name}</h3>
            <p className="desc">{agent.description || "无描述"}</p>
            <div className="tag-row">
              {agent.tags.map((t) => (
                <span className="tag" key={t}>
                  {t}
                </span>
              ))}
              {agent.subagent_details.map((s) => (
                <span className="tag accent" key={s.id}>
                  {s.delegate_tool_name || s.id}
                </span>
              ))}
            </div>
            <div className="mono" style={{ fontSize: 10, color: "var(--ink-mute)" }}>
              skills: {agent.skills.join(", ") || "-"}
            </div>
          </article>
        ))}
      </div>

      <h2
        className="mono"
        style={{ fontSize: 12, color: "var(--ink-mute)", marginBottom: 12 }}
      >
        [ 子智能体 ]
      </h2>
      <div className="agent-grid">
        {subs.map((agent) => (
          <article className="agent-card" key={agent.id}>
            <h3>{agent.name}</h3>
            <p className="desc">{agent.description || "无描述"}</p>
            <div className="tag-row">
              {agent.delegate_tool_name ? (
                <span className="tag accent">{agent.delegate_tool_name}</span>
              ) : null}
              {agent.tools.slice(0, 6).map((t) => (
                <span className="tag" key={t}>
                  {t}
                </span>
              ))}
              {agent.tools.length > 6 ? (
                <span className="tag">+{agent.tools.length - 6}</span>
              ) : null}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

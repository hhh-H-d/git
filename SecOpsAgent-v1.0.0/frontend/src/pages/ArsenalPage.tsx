import { useEffect, useState } from "react";
import { api } from "../api/client";
import { McpToolList } from "../components/McpToolList";
import type { SkillSummary, ToolSummary } from "../types";

export function ArsenalPage() {
  const [tools, setTools] = useState<ToolSummary[]>([]);
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [mcpTools, setMcpTools] = useState<Array<{ name: string; description: string; server_name?: string }>>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api<ToolSummary[]>("/tools"),
      api<SkillSummary[]>("/skills"),
      api<Array<{ name: string; description: string; server_name?: string }>>("/mcp/tools").catch(() => []),
    ])
      .then(([t, s, m]) => {
        setTools(t);
        setSkills(s);
        setMcpTools(m);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const builtin = tools.filter((t) => !t.name.startsWith("mcp_"));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>工具库</h1>
          <p>内置工具、MCP 工具与 Skill playbook，供 Agent 调用。</p>
        </div>
      </div>

      {error ? (
        <div className="panel" style={{ marginBottom: 16 }}>
          <div className="panel-body" style={{ color: "var(--accent)" }}>
            {error}
          </div>
        </div>
      ) : null}

      <div className="panel" style={{ marginBottom: 20 }}>
        <div className="panel-head">
          <span>[ Skills ]</span>
          <span>{skills.length}</span>
        </div>
        <div className="panel-body">
          <div className="agent-grid">
            {skills.map((s) => (
              <article className="agent-card" key={s.id}>
                <h3 style={{ fontSize: 16 }}>{s.name}</h3>
                <p className="desc">{s.description || s.id}</p>
              </article>
            ))}
          </div>
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 20 }}>
        <div className="panel-head">
          <span>[ Builtin Tools ]</span>
          <span>{builtin.length}</span>
        </div>
        <div className="tool-list">
          {builtin.map((t) => (
            <div className="tool-row" key={t.name}>
              <div className="name">{t.name}</div>
              <div className="desc">{t.description || "-"}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <span>[ MCP Tools ]</span>
          <span>{mcpTools.length}</span>
        </div>
        <div className="panel-body" style={{ paddingTop: 12 }}>
          <McpToolList
            tools={mcpTools}
            emptyHint="暂无 MCP 工具。请到「设置」添加 MCP Server 并测试同步。"
          />
        </div>
      </div>
    </div>
  );
}

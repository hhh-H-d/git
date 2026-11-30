import { useMemo, useState } from "react";
import { CaretDown, CaretUp } from "@phosphor-icons/react";

export interface McpToolItem {
  name: string;
  description?: string;
  qualified_name?: string;
  server_name?: string;
}

function stripLeadingTags(text: string): { tags: string[]; body: string } {
  const tags: string[] = [];
  let body = (text || "").trim();
  while (true) {
    const m = body.match(/^\[([^\]]+)\]\s*/);
    if (!m) break;
    tags.push(m[1]);
    body = body.slice(m[0].length).trimStart();
  }
  return { tags, body };
}

/** 展示用短名：去掉 mcp_<server>_ 前缀，保留可读后缀 */
export function displayToolName(tool: McpToolItem): string {
  const raw = (tool.name || tool.qualified_name || "").trim();
  if (!raw) return "-";
  const stripped = raw.replace(/^mcp_[a-zA-Z0-9]+_/, "");
  return stripped || raw;
}

/** 将「1. xxx 2. xxx」等挤在一行的说明拆成多行，便于阅读 */
function formatDescriptionBody(body: string): string {
  return body
    .replace(/\s*([1-9]\d*[\.、）)])\s+/g, "\n$1 ")
    .replace(/\s*(核心规则|参数|示例|约束|注意|用法)[:：]\s*/g, "\n$1：")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function previewText(body: string, max = 140): string {
  const oneLine = body.replace(/\s+/g, " ").trim();
  if (oneLine.length <= max) return oneLine;
  return `${oneLine.slice(0, max).replace(/\s+\S*$/, "")}…`;
}

function McpToolRow({ tool }: { tool: McpToolItem }) {
  const [open, setOpen] = useState(false);
  const fullName = tool.qualified_name || tool.name;
  const shortName = displayToolName(tool);

  const { tags, body } = useMemo(() => {
    const parsed = stripLeadingTags(tool.description || "");
    if (tool.server_name && !parsed.tags.includes(tool.server_name)) {
      parsed.tags.unshift(tool.server_name);
    }
    return parsed;
  }, [tool.description, tool.server_name]);

  const formatted = useMemo(() => formatDescriptionBody(body || "-"), [body]);
  const needsToggle = (body || "").replace(/\s+/g, " ").trim().length > 140;

  return (
    <div className={`mcp-tool-card${open ? " is-open" : ""}`}>
      <div className="mcp-tool-card-head">
        <div className="mcp-tool-card-titles">
          <div className="mcp-tool-short" title={fullName}>
            {shortName}
          </div>
          {fullName && fullName !== shortName ? (
            <div className="mcp-tool-full" title={fullName}>
              {fullName}
            </div>
          ) : null}
        </div>
        {tags.length ? (
          <div className="mcp-tool-tags">
            {tags.slice(0, 3).map((tag) => (
              <span className="mcp-tool-tag" key={tag}>
                {tag}
              </span>
            ))}
          </div>
        ) : null}
      </div>

      <div className={`mcp-tool-desc${open ? " is-expanded" : ""}`}>
        {open ? formatted : previewText(body || "-")}
      </div>

      {needsToggle ? (
        <button
          type="button"
          className="mcp-tool-toggle"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
        >
          {open ? (
            <>
              <CaretUp size={14} />
              收起说明
            </>
          ) : (
            <>
              <CaretDown size={14} />
              展开完整说明
            </>
          )}
        </button>
      ) : null}
    </div>
  );
}

export function McpToolList({
  tools,
  emptyHint,
}: {
  tools: McpToolItem[];
  emptyHint?: string;
}) {
  if (!tools.length) {
    return (
      <div className="mcp-tools-empty">{emptyHint || "暂无工具"}</div>
    );
  }

  return (
    <div className="mcp-tool-list">
      {tools.map((t) => (
        <McpToolRow key={t.qualified_name || t.name} tool={t} />
      ))}
    </div>
  );
}

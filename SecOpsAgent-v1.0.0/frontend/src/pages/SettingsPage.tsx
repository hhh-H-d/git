import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowsClockwise,
  CircleNotch,
  FloppyDisk,
  Info,
  Key,
  Plugs,
  Plus,
  Trash,
  WarningCircle,
  CheckCircle,
} from "@phosphor-icons/react";
import { api } from "../api/client";
import { McpToolList } from "../components/McpToolList";
import type { AgentSummary, MCPServer } from "../types";

type Transport = MCPServer["transport"];

interface FormState {
  name: string;
  enabled: boolean;
  transport: Transport;
  command: string;
  argsText: string;
  envText: string;
  url: string;
  headersText: string;
  timeout: string;
  verify_ssl: boolean;
  attach_to_agents: boolean;
  attach_agent_ids_text: string;
  native_tool_names: boolean;
  tool_prefix: string;
}

const EMPTY: FormState = {
  name: "",
  enabled: true,
  transport: "stdio",
  command: "",
  argsText: "",
  envText: "",
  url: "",
  headersText: "",
  timeout: "60",
  verify_ssl: true,
  attach_to_agents: true,
  attach_agent_ids_text: "",
  native_tool_names: false,
  tool_prefix: "",
};

function parseArgs(text: string): string[] {
  return text
    .split(/\n|,/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function stripQuotes(text: string): string {
  const t = text.trim();
  if (
    (t.startsWith('"') && t.endsWith('"') && t.length >= 2) ||
    (t.startsWith("'") && t.endsWith("'") && t.length >= 2)
  ) {
    return t.slice(1, -1).trim();
  }
  return t;
}

function parseKv(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const idx = trimmed.indexOf("=");
    if (idx <= 0) continue;
    const key = stripQuotes(trimmed.slice(0, idx).replace(/":\s*$/, "").trim());
    const value = stripQuotes(trimmed.slice(idx + 1).trim());
    if (key) out[key] = value;
  }
  return out;
}

function kvText(obj: Record<string, string> | undefined): string {
  return Object.entries(obj || {})
    .map(([k, v]) => `${k}=${v}`)
    .join("\n");
}

function parseAgentIds(text: string): string[] {
  return text
    .split(/[\n,]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function agentIdsText(ids: string[] | undefined): string {
  return (ids || []).join("\n");
}

function toForm(server: MCPServer): FormState {
  return {
    name: server.name,
    enabled: server.enabled,
    transport: server.transport,
    command: server.command || "",
    argsText: (server.args || []).join("\n"),
    envText: kvText(server.env),
    url: server.url || "",
    headersText: kvText(server.headers),
    timeout: String(server.timeout ?? 60),
    verify_ssl: server.verify_ssl !== false,
    attach_to_agents: server.attach_to_agents !== false,
    attach_agent_ids_text: agentIdsText(server.attach_agent_ids),
    native_tool_names: Boolean(server.native_tool_names),
    tool_prefix: server.tool_prefix || "",
  };
}

function toPayload(form: FormState) {
  return {
    name: form.name.trim(),
    enabled: form.enabled,
    transport: form.transport,
    command: form.command.trim(),
    args: parseArgs(form.argsText),
    env: parseKv(form.envText),
    url: form.url.trim(),
    headers: parseKv(form.headersText),
    timeout: Number(form.timeout) || 60,
    verify_ssl: form.verify_ssl,
    attach_to_agents: form.attach_to_agents,
    attach_agent_ids: parseAgentIds(form.attach_agent_ids_text),
    native_tool_names: form.native_tool_names,
    tool_prefix: form.tool_prefix.trim(),
  };
}

export function SettingsPage() {
  // keep LLM settings in same page — import dynamically from remaining component
  return <SettingsCombined />;
}

function SettingsCombined() {
  return (
    <div className="page settings-page">
      <div className="page-head">
        <div>
          <h1>系统设置</h1>
          <p>配置模型接口、测绘凭据与 MCP Server。MCP 工具挂载到「网络安全运营经理」Agent。</p>
        </div>
      </div>
      <LLMSettingsPanel />
      <CredentialsSettingsPanel />
      <MCPSettingsPanel />
    </div>
  );
}

const LITELLM_PROVIDER_GROUPS: { title: string; items: string[] }[] = [
  {
    title: "常用",
    items: ["openai", "deepseek", "anthropic", "gemini", "dashscope", "qwen", "ollama", "openrouter"],
  },
  {
    title: "云与托管",
    items: ["azure", "azure_ai", "bedrock", "vertex_ai", "groq", "together_ai", "fireworks_ai", "hosted_vllm"],
  },
  {
    title: "其他",
    items: ["mistral", "cohere", "perplexity", "xai", "moonshot", "zai", "volcengine", "huggingface", "llamafile"],
  },
];

function LiteLLMModelHelpPopover() {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div className="help-popover-wrap" ref={wrapRef}>
      <button
        type="button"
        className="help-popover-trigger"
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((v) => !v)}
      >
        <Info size={15} weight="fill" />
        填写说明
      </button>
      {open ? (
        <div className="help-popover" role="dialog" aria-label="LiteLLM 模型填写说明">
          <div className="help-popover-head">
            <strong>LiteLLM 模型填写说明</strong>
            <button type="button" className="help-popover-close" onClick={() => setOpen(false)} aria-label="关闭">
              ×
            </button>
          </div>
          <div className="help-popover-body">
            <p className="help-popover-lead">
              本系统通过 LiteLLM 统一调用模型。请填写 <strong>Base URL</strong> 与 <strong>Model</strong>，格式为{" "}
              <code>provider/模型名</code> 或仅填模型名（见下方规则）。
            </p>

            <section>
              <h4>填写规则</h4>
              <ul>
                <li>
                  <strong>带 provider 前缀</strong>：如 <code>deepseek/deepseek-chat</code>、
                  <code>anthropic/claude-sonnet-4-20250514</code>
                </li>
                <li>
                  <strong>仅模型名 + Base URL</strong>：未写前缀时，系统会按 Base URL 自动推断 provider；无法推断时默认走{" "}
                  <code>openai/</code> 兼容路由
                </li>
                <li>
                  <strong>Base URL 自动识别</strong>：URL 含 <code>deepseek</code> → <code>deepseek/</code>；含{" "}
                  <code>dashscope</code> / <code>aliyuncs</code> → <code>dashscope/</code>；含{" "}
                  <code>openrouter.ai</code> → <code>openrouter/</code>；含 <code>moonshot.cn</code> →{" "}
                  <code>moonshot/</code>
                </li>
                <li>
                  DeepSeek 官方 API 请用 <code>deepseek-chat</code>，勿填 <code>openai/deepseek-...</code>
                </li>
              </ul>
            </section>

            <section>
              <h4>配置示例</h4>
              <dl className="help-popover-examples">
                <div>
                  <dt>DeepSeek</dt>
                  <dd>
                    Base URL：<code>https://api.deepseek.com/v1</code>
                    <br />
                    Model：<code>deepseek-chat</code> 或 <code>deepseek-reasoner</code>
                  </dd>
                </div>
                <div>
                  <dt>OpenAI 兼容网关</dt>
                  <dd>
                    Base URL：<code>https://your-gateway/v1</code>
                    <br />
                    Model：<code>gpt-4o</code> 或 <code>openai/gpt-4o</code>
                  </dd>
                </div>
                <div>
                  <dt>通义 DashScope</dt>
                  <dd>
                    Base URL：<code>https://dashscope.aliyuncs.com/compatible-mode/v1</code>
                    <br />
                    Model：<code>qwen-plus</code> 或 <code>dashscope/qwen-plus</code>
                  </dd>
                </div>
                <div>
                  <dt>本地 Ollama</dt>
                  <dd>
                    Base URL：<code>http://127.0.0.1:11434</code>
                    <br />
                    Model：<code>ollama/llama3</code>
                  </dd>
                </div>
              </dl>
            </section>

            <section>
              <h4>支持的 Provider 前缀</h4>
              <div className="help-popover-tags">
                {LITELLM_PROVIDER_GROUPS.map((group) => (
                  <div key={group.title} className="help-popover-tag-group">
                    <span className="help-popover-tag-label">{group.title}</span>
                    {group.items.map((item) => (
                      <code key={item} className="help-popover-tag">
                        {item}/
                      </code>
                    ))}
                  </div>
                ))}
              </div>
            </section>

            <p className="help-popover-note">
              <strong>Thinking 模式</strong> 适用于支持推理的模型（如 <code>deepseek-reasoner</code>）。普通 chat
              模型请关闭，否则可能连接失败。
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function LLMSettingsPanel() {
  // Re-export original LLM form by reading current SettingsPage logic inline would be huge.
  // Instead keep LLM panel as previous SettingsPage content extracted.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted) return null;
  return <LLMForm />;
}

function LLMForm() {
  const [form, setForm] = useState({
    openai_base_url: "https://api.openai.com/v1",
    llm_model: "deepseek-chat",
    openai_temperature: "0.2",
    openai_api_key: "",
    thinking_enabled: false,
    stream_enabled: true,
  });
  const [meta, setMeta] = useState<{
    api_key_configured: boolean;
    api_key_masked: string;
    source: string;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [clearKey, setClearKey] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const data = await api<{
        openai_base_url: string;
        llm_model: string;
        openai_temperature: number;
        thinking_enabled: boolean;
        stream_enabled: boolean;
        api_key_configured: boolean;
        api_key_masked: string;
        source: string;
      }>("/settings/llm");
      setForm({
        openai_base_url: data.openai_base_url,
        llm_model: data.llm_model,
        openai_temperature: String(data.openai_temperature ?? 0.2),
        openai_api_key: "",
        thinking_enabled: Boolean(data.thinking_enabled),
        stream_enabled: data.stream_enabled !== false,
      });
      setMeta({
        api_key_configured: data.api_key_configured,
        api_key_masked: data.api_key_masked,
        source: data.source,
      });
      setClearKey(false);
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const payload = () => {
    const temperature = Number(form.openai_temperature);
    return {
      openai_base_url: form.openai_base_url.trim(),
      llm_model: form.llm_model.trim(),
      openai_temperature: Number.isFinite(temperature) ? temperature : 0.2,
      thinking_enabled: form.thinking_enabled,
      stream_enabled: form.stream_enabled,
      openai_api_key: clearKey ? "" : form.openai_api_key.trim() || undefined,
      clear_api_key: clearKey,
    };
  };

  const onSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      const data = await api<{
        api_key_configured: boolean;
        api_key_masked: string;
        source: string;
      }>("/settings/llm", { method: "PUT", body: JSON.stringify(payload()) });
      setForm((prev) => ({ ...prev, openai_api_key: "" }));
      setMeta({
        api_key_configured: data.api_key_configured,
        api_key_masked: data.api_key_masked,
        source: data.source,
      });
      setClearKey(false);
      setMessage({ tone: "ok", text: "模型配置已保存，立即生效。" });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setSaving(false);
    }
  };

  const onTest = async () => {
    setTesting(true);
    setMessage(null);
    try {
      const body = payload();
      const result = await api<{ ok: boolean; model: string; base_url: string; reply: string }>(
        "/settings/llm/test",
        {
          method: "POST",
          body: JSON.stringify({
            openai_base_url: body.openai_base_url,
            llm_model: body.llm_model,
            openai_temperature: body.openai_temperature,
            thinking_enabled: body.thinking_enabled,
            stream_enabled: body.stream_enabled,
            openai_api_key: form.openai_api_key.trim() || undefined,
          }),
        },
      );
      setMessage({
        tone: "ok",
        text: `连通成功 · ${result.model} @ ${result.base_url}${result.reply ? ` · 回复：${result.reply}` : ""}`,
      });
    } catch (err) {
      setMessage({ tone: "err", text: `连通失败：${err instanceof Error ? err.message : String(err)}` });
    } finally {
      setTesting(false);
    }
  };

  return (
    <>
      {message ? (
        <div className={`settings-banner ${message.tone}`}>
          {message.tone === "ok" ? <CheckCircle size={18} weight="fill" /> : <WarningCircle size={18} weight="fill" />}
          <span>{message.text}</span>
        </div>
      ) : null}
      <form className="panel settings-panel" onSubmit={onSave}>
        <div className="panel-head">
          <div className="panel-head-title">
            <div className="panel-head-title-row">
              <strong>模型配置</strong>
              <LiteLLMModelHelpPopover />
            </div>
            <span>OpenAI 兼容接口 · LiteLLM</span>
          </div>
          <span className="settings-source">
            {loading ? "加载中…" : meta ? `来源 ${meta.source === "db" ? "已保存配置" : "内置默认"}` : ""}
          </span>
        </div>
        <div className="panel-body">
          <div className="settings-grid">
            <div className="field">
              <label htmlFor="base_url">Base URL</label>
              <input
                id="base_url"
                value={form.openai_base_url}
                onChange={(e) => setForm((p) => ({ ...p, openai_base_url: e.target.value }))}
                disabled={loading || saving}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="model">Model</label>
              <input
                id="model"
                value={form.llm_model}
                onChange={(e) => setForm((p) => ({ ...p, llm_model: e.target.value }))}
                disabled={loading || saving}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="temperature">Temperature</label>
              <input
                id="temperature"
                type="number"
                min={0}
                max={2}
                step={0.1}
                value={form.openai_temperature}
                onChange={(e) => setForm((p) => ({ ...p, openai_temperature: e.target.value }))}
                disabled={loading || saving}
              />
            </div>
            <div className="field settings-span-2 settings-toggles">
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={form.thinking_enabled}
                  onChange={(e) => setForm((p) => ({ ...p, thinking_enabled: e.target.checked }))}
                  disabled={loading || saving}
                />
                启用 Thinking 模式
              </label>
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={form.stream_enabled}
                  onChange={(e) => setForm((p) => ({ ...p, stream_enabled: e.target.checked }))}
                  disabled={loading || saving}
                />
                流式输出
              </label>
            </div>
            <div className="field settings-span-2">
              <label htmlFor="api_key">API Key</label>
              <input
                id="api_key"
                type="password"
                autoComplete="off"
                value={form.openai_api_key}
                onChange={(e) => {
                  setClearKey(false);
                  setForm((p) => ({ ...p, openai_api_key: e.target.value }));
                }}
                placeholder={
                  meta?.api_key_configured
                    ? `已保存 ${meta.api_key_masked} · 留空则保持不变`
                    : "在此填写并保存到本地数据库"
                }
                disabled={loading || saving || clearKey}
              />
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={clearKey}
                  onChange={(e) => {
                    setClearKey(e.target.checked);
                    if (e.target.checked) setForm((p) => ({ ...p, openai_api_key: "" }));
                  }}
                  disabled={loading || saving}
                />
                清除已保存的 API Key
              </label>
            </div>
          </div>
          <div className="btn-row settings-actions">
            <button className="btn" type="submit" disabled={loading || saving || testing}>
              {saving ? <CircleNotch size={16} className="spin" /> : <FloppyDisk size={16} />}
              保存
            </button>
            <button className="btn ghost" type="button" onClick={() => void onTest()} disabled={loading || saving || testing}>
              {testing ? <CircleNotch size={16} className="spin" /> : <Plugs size={16} />}
              测试连接
            </button>
          </div>
        </div>
      </form>
    </>
  );
}

type CredentialsMeta = {
  quake_api_key_configured: boolean;
  quake_api_key_masked: string;
  hunter_api_key_configured: boolean;
  hunter_api_key_masked: string;
  fofa_email_configured: boolean;
  fofa_email_masked: string;
  fofa_api_key_configured: boolean;
  fofa_api_key_masked: string;
  authorized_domain: string;
};

function CredentialsSettingsPanel() {
  const [form, setForm] = useState({
    quake_api_key: "",
    hunter_api_key: "",
    fofa_email: "",
    fofa_api_key: "",
  });
  const [meta, setMeta] = useState<CredentialsMeta | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [clearQuake, setClearQuake] = useState(false);
  const [clearHunter, setClearHunter] = useState(false);
  const [clearFofaEmail, setClearFofaEmail] = useState(false);
  const [clearFofa, setClearFofa] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const data = await api<CredentialsMeta>("/settings/credentials");
      setMeta(data);
      setForm({
        quake_api_key: "",
        hunter_api_key: "",
        fofa_email: "",
        fofa_api_key: "",
      });
      setClearQuake(false);
      setClearHunter(false);
      setClearFofaEmail(false);
      setClearFofa(false);
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const onSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      const data = await api<CredentialsMeta>("/settings/credentials", {
        method: "PUT",
        body: JSON.stringify({
          quake_api_key: clearQuake ? "" : form.quake_api_key.trim() || undefined,
          hunter_api_key: clearHunter ? "" : form.hunter_api_key.trim() || undefined,
          fofa_email: clearFofaEmail ? "" : form.fofa_email.trim() || undefined,
          fofa_api_key: clearFofa ? "" : form.fofa_api_key.trim() || undefined,
          clear_quake_api_key: clearQuake,
          clear_hunter_api_key: clearHunter,
          clear_fofa_email: clearFofaEmail,
          clear_fofa_api_key: clearFofa,
        }),
      });
      setMeta(data);
      setForm({
        quake_api_key: "",
        hunter_api_key: "",
        fofa_email: "",
        fofa_api_key: "",
      });
      setClearQuake(false);
      setClearHunter(false);
      setClearFofaEmail(false);
      setClearFofa(false);
      setMessage({ tone: "ok", text: "测绘凭据已保存，立即生效。" });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      {message ? (
        <div className={`settings-banner ${message.tone}`}>
          {message.tone === "ok" ? <CheckCircle size={18} weight="fill" /> : <WarningCircle size={18} weight="fill" />}
          <span>{message.text}</span>
        </div>
      ) : null}
      <form className="panel settings-panel" onSubmit={onSave}>
        <div className="panel-head">
          <div className="panel-head-title">
            <div className="panel-head-title-row">
              <Key size={18} weight="duotone" />
              <strong>测绘凭据</strong>
            </div>
            <span>
              Hunter / FOFA / Quake · 授权域名 {meta?.authorized_domain || "sctbc.net"}
            </span>
          </div>
          <span className="settings-source">{loading ? "加载中…" : "写入本地数据库"}</span>
        </div>
        <div className="panel-body">
          <div className="settings-grid">
            <div className="field settings-span-2">
              <label htmlFor="quake_api_key">Quake API Key</label>
              <input
                id="quake_api_key"
                type="password"
                autoComplete="off"
                value={form.quake_api_key}
                onChange={(e) => {
                  setClearQuake(false);
                  setForm((p) => ({ ...p, quake_api_key: e.target.value }));
                }}
                placeholder={
                  meta?.quake_api_key_configured
                    ? `已保存 ${meta.quake_api_key_masked} · 留空则保持不变`
                    : "填写后保存到本地数据库"
                }
                disabled={loading || saving || clearQuake}
              />
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={clearQuake}
                  onChange={(e) => {
                    setClearQuake(e.target.checked);
                    if (e.target.checked) setForm((p) => ({ ...p, quake_api_key: "" }));
                  }}
                  disabled={loading || saving}
                />
                清除 Quake Key
              </label>
            </div>
            <div className="field settings-span-2">
              <label htmlFor="hunter_api_key">Hunter API Key</label>
              <input
                id="hunter_api_key"
                type="password"
                autoComplete="off"
                value={form.hunter_api_key}
                onChange={(e) => {
                  setClearHunter(false);
                  setForm((p) => ({ ...p, hunter_api_key: e.target.value }));
                }}
                placeholder={
                  meta?.hunter_api_key_configured
                    ? `已保存 ${meta.hunter_api_key_masked} · 留空则保持不变`
                    : "奇安信 Hunter 平台 API Key"
                }
                disabled={loading || saving || clearHunter}
              />
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={clearHunter}
                  onChange={(e) => {
                    setClearHunter(e.target.checked);
                    if (e.target.checked) setForm((p) => ({ ...p, hunter_api_key: "" }));
                  }}
                  disabled={loading || saving}
                />
                清除 Hunter Key
              </label>
            </div>
            <div className="field">
              <label htmlFor="fofa_email">FOFA 邮箱</label>
              <input
                id="fofa_email"
                type="email"
                autoComplete="off"
                value={form.fofa_email}
                onChange={(e) => {
                  setClearFofaEmail(false);
                  setForm((p) => ({ ...p, fofa_email: e.target.value }));
                }}
                placeholder={
                  meta?.fofa_email_configured
                    ? `已保存 ${meta.fofa_email_masked} · 留空则保持不变`
                    : "注册 FOFA 时使用的邮箱"
                }
                disabled={loading || saving || clearFofaEmail}
              />
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={clearFofaEmail}
                  onChange={(e) => {
                    setClearFofaEmail(e.target.checked);
                    if (e.target.checked) setForm((p) => ({ ...p, fofa_email: "" }));
                  }}
                  disabled={loading || saving}
                />
                清除 FOFA 邮箱
              </label>
            </div>
            <div className="field">
              <label htmlFor="fofa_api_key">FOFA API Key</label>
              <input
                id="fofa_api_key"
                type="password"
                autoComplete="off"
                value={form.fofa_api_key}
                onChange={(e) => {
                  setClearFofa(false);
                  setForm((p) => ({ ...p, fofa_api_key: e.target.value }));
                }}
                placeholder={
                  meta?.fofa_api_key_configured
                    ? `已保存 ${meta.fofa_api_key_masked} · 留空则保持不变`
                    : "FOFA 个人中心 API Key"
                }
                disabled={loading || saving || clearFofa}
              />
              <label className="settings-check">
                <input
                  type="checkbox"
                  checked={clearFofa}
                  onChange={(e) => {
                    setClearFofa(e.target.checked);
                    if (e.target.checked) setForm((p) => ({ ...p, fofa_api_key: "" }));
                  }}
                  disabled={loading || saving}
                />
                清除 FOFA Key
              </label>
            </div>
          </div>
          <p className="field-hint" style={{ marginTop: 8 }}>
            密钥仅保存在本机 SQLite，接口响应中只返回掩码。侦查 Agent 只从此处读取，不读环境变量与 MCP。
          </p>
          <div className="btn-row settings-actions">
            <button className="btn" type="submit" disabled={loading || saving}>
              {saving ? <CircleNotch size={16} className="spin" /> : <FloppyDisk size={16} />}
              保存凭据
            </button>
          </div>
        </div>
      </form>
    </>
  );
}

function MCPSettingsPanel() {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [agentOptions, setAgentOptions] = useState<AgentSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const list = await api<MCPServer[]>("/mcp/servers");
      setServers(list);
      if (selectedId) {
        const found = list.find((s) => s.id === selectedId);
        if (found) setForm(toForm(found));
      }
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    void api<AgentSummary[]>("/agents")
      .then(setAgentOptions)
      .catch(() => setAgentOptions([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const select = (server: MCPServer) => {
    setSelectedId(server.id);
    setForm(toForm(server));
    setMessage(null);
  };

  const startCreate = () => {
    setSelectedId(null);
    setForm(EMPTY);
    setMessage(null);
  };

  const onSave = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const body = toPayload(form);
      if (!body.name) throw new Error("请填写名称");
      let server: MCPServer;
      if (selectedId) {
        server = await api<MCPServer>(`/mcp/servers/${selectedId}`, {
          method: "PUT",
          body: JSON.stringify(body),
        });
      } else {
        server = await api<MCPServer>("/mcp/servers", {
          method: "POST",
          body: JSON.stringify(body),
        });
      }
      setSelectedId(server.id);
      setForm(toForm(server));
      await load();
      setMessage({ tone: "ok", text: "MCP Server 已保存。" });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setBusy(false);
    }
  };

  const onTest = async () => {
    if (!selectedId) {
      setMessage({ tone: "err", text: "请先保存后再测试连接。" });
      return;
    }
    setBusy(true);
    setMessage({ tone: "ok", text: "正在保存配置并测试连接…" });
    try {
      const body = toPayload(form);
      if (!body.name) throw new Error("请填写名称");
      if (body.transport === "stdio" && !body.command) throw new Error("stdio 模式需要填写 command");
      if ((body.transport === "sse" || body.transport === "streamable_http") && !body.url) {
        throw new Error(`${body.transport} 模式需要填写 URL`);
      }

      const saved = await api<MCPServer>(`/mcp/servers/${selectedId}`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      setForm(toForm(saved));

      const timeoutMs = (Number(form.timeout) || 60) * 1000 + 20000;
      const result = await api<{ ok: boolean; tool_count: number }>(`/mcp/servers/${selectedId}/test`, {
        method: "POST",
        timeoutMs,
      });
      await load();
      setMessage({ tone: "ok", text: `连通成功，发现 ${result.tool_count} 个工具。` });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setBusy(false);
    }
  };

  const onRefresh = async () => {
    if (!selectedId) return;
    setBusy(true);
    try {
      const server = await api<MCPServer>(`/mcp/servers/${selectedId}/refresh`, { method: "POST" });
      setForm(toForm(server));
      await load();
      setMessage({ tone: "ok", text: `已刷新，${server.tool_count} 个工具。` });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async () => {
    if (!selectedId) return;
    if (!window.confirm("确认删除该 MCP Server？")) return;
    setBusy(true);
    try {
      await api(`/mcp/servers/${selectedId}`, { method: "DELETE" });
      setSelectedId(null);
      setForm(EMPTY);
      await load();
      setMessage({ tone: "ok", text: "已删除。" });
    } catch (err) {
      setMessage({ tone: "err", text: err instanceof Error ? err.message : String(err) });
    } finally {
      setBusy(false);
    }
  };

  const selected = servers.find((s) => s.id === selectedId) || null;

  return (
    <div className="panel settings-panel">
      <div className="panel-head">
        <div className="panel-head-title">
          <strong>MCP 服务对接</strong>
          <span>统一管理 XDR 等外部 MCP 工具</span>
        </div>
        <button type="button" className="btn ghost" onClick={startCreate} disabled={busy}>
          <Plus size={14} />
          新增
        </button>
      </div>
      <div className="panel-body mcp-layout">
        {message ? (
          <div className={`settings-banner ${message.tone}`}>
            {message.tone === "ok" ? <CheckCircle size={18} weight="fill" /> : <WarningCircle size={18} weight="fill" />}
            <span>{message.text}</span>
          </div>
        ) : null}

        <aside className="mcp-sidebar">
          <div className="mcp-sidebar-head">已配置服务</div>
          {loading ? <div className="mcp-empty">加载中…</div> : null}
          {!loading && !servers.length ? (
            <div className="mcp-empty">
              暂无 MCP Server
              <br />
              点击右上角「新增」开始配置
            </div>
          ) : null}
          {servers.map((s) => (
            <button
              key={s.id}
              type="button"
              className={`mcp-server-item ${selectedId === s.id ? "active" : ""}`}
              onClick={() => select(s)}
            >
              <div className="name">
                {s.name}
                {!s.enabled ? <span className="badge">已停用</span> : null}
              </div>
              <div className="meta">
                <span className="mcp-transport-tag">{s.transport}</span>
                <span className="mcp-tool-count">{s.tool_count} 个工具</span>
              </div>
              {s.last_error ? <div className="err">{s.last_error}</div> : null}
            </button>
          ))}
        </aside>

        <form className="mcp-form" onSubmit={onSave}>
          <div className="settings-section">
            <h3 className="settings-section-title">基本信息</h3>
            <div className="settings-grid">
              <div className="field">
                <label>名称</label>
                <input
                  value={form.name}
                  onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                  placeholder="xdr / filesystem"
                  disabled={busy}
                  required
                />
              </div>
              <div className="field">
                <label>连接方式</label>
                <div className="transport-tabs" role="tablist" aria-label="Transport">
                  {(["stdio", "sse", "streamable_http"] as Transport[]).map((t) => (
                    <button
                      key={t}
                      type="button"
                      className={`transport-tab ${form.transport === t ? "active" : ""}`}
                      onClick={() => setForm((p) => ({ ...p, transport: t }))}
                      disabled={busy}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="settings-section">
            <h3 className="settings-section-title">连接参数</h3>
            <div className="settings-grid">
              {form.transport === "stdio" ? (
                <>
                  <div className="field settings-span-2">
                    <label>Command</label>
                    <input
                      value={form.command}
                      onChange={(e) => setForm((p) => ({ ...p, command: e.target.value }))}
                      placeholder="npx / uvx / python"
                      disabled={busy}
                    />
                  </div>
                  <div className="field settings-span-2">
                    <label>Args（每行一个）</label>
                    <textarea
                      value={form.argsText}
                      onChange={(e) => setForm((p) => ({ ...p, argsText: e.target.value }))}
                      rows={3}
                      placeholder={"-y\n@modelcontextprotocol/server-filesystem\n/tmp"}
                      disabled={busy}
                    />
                  </div>
                  <div className="field settings-span-2">
                    <label>Env（KEY=VALUE，每行一个）</label>
                    <textarea
                      value={form.envText}
                      onChange={(e) => setForm((p) => ({ ...p, envText: e.target.value }))}
                      rows={3}
                      disabled={busy}
                    />
                  </div>
                </>
              ) : (
                <>
                  <div className="field settings-span-2">
                    <label>URL</label>
                    <input
                      value={form.url}
                      onChange={(e) => setForm((p) => ({ ...p, url: e.target.value }))}
                      placeholder="https://host:port/sse"
                      disabled={busy}
                    />
                  </div>
                  <div className="field settings-span-2">
                    <label>Headers（KEY=VALUE，每行一个）</label>
                    <textarea
                      value={form.headersText}
                      onChange={(e) => setForm((p) => ({ ...p, headersText: e.target.value }))}
                      rows={3}
                      placeholder={"Authorization=Bearer …\n# 每行 KEY=VALUE，勿加引号"}
                      disabled={busy}
                    />
                  </div>
                  <label className="settings-toggle-card settings-span-2">
                    <input
                      type="checkbox"
                      checked={!form.verify_ssl}
                      onChange={(e) => setForm((p) => ({ ...p, verify_ssl: !e.target.checked }))}
                      disabled={busy}
                    />
                    <span>
                      <strong>跳过 SSL 证书校验</strong>
                      <span className="field-hint">内网或自签 HTTPS 证书时需开启</span>
                    </span>
                  </label>
                </>
              )}

              <div className="field">
                <label>Timeout (s)</label>
                <input
                  type="number"
                  min={5}
                  value={form.timeout}
                  onChange={(e) => setForm((p) => ({ ...p, timeout: e.target.value }))}
                  disabled={busy}
                />
              </div>
              <div className="field">
                <label>工具名前缀</label>
                <input
                  value={form.tool_prefix}
                  onChange={(e) => setForm((p) => ({ ...p, tool_prefix: e.target.value }))}
                  placeholder="默认 mcp_{id}_"
                  disabled={busy || form.native_tool_names}
                />
              </div>
              <label className="settings-toggle-card settings-span-2">
                <input
                  type="checkbox"
                  checked={form.native_tool_names}
                  onChange={(e) => setForm((p) => ({ ...p, native_tool_names: e.target.checked }))}
                  disabled={busy}
                />
                <span>
                  <strong>保持 MCP 原始工具名</strong>
                  <span className="field-hint">如 XDR 工具原名；适合已文档化的工具名</span>
                </span>
              </label>
            </div>
          </div>

          <div className="settings-section">
            <h3 className="settings-section-title">挂载策略</h3>
            <div className="settings-toggles">
              <label className="settings-toggle-card">
                <input
                  type="checkbox"
                  checked={form.enabled}
                  onChange={(e) => setForm((p) => ({ ...p, enabled: e.target.checked }))}
                  disabled={busy}
                />
                <span>
                  <strong>启用服务</strong>
                  <span className="field-hint">关闭后不会加载该 MCP 的工具</span>
                </span>
              </label>
              <label className="settings-toggle-card">
                <input
                  type="checkbox"
                  checked={form.attach_to_agents}
                  onChange={(e) => setForm((p) => ({ ...p, attach_to_agents: e.target.checked }))}
                  disabled={busy}
                />
                <span>
                  <strong>挂载到网络安全运营经理</strong>
                  <span className="field-hint">仅 supervisor Agent（mcp: true）</span>
                </span>
              </label>
            </div>
            <div className="field settings-span-2" style={{ marginTop: 12 }}>
              <label>挂载到指定 Agent（每行一个 ID）</label>
              <textarea
                value={form.attach_agent_ids_text}
                onChange={(e) => setForm((p) => ({ ...p, attach_agent_ids_text: e.target.value }))}
                rows={3}
                placeholder={"资产侦查Agent\n漏洞扫描Agent"}
                disabled={busy}
              />
              {agentOptions.length ? (
                <div className="field-hint">
                  可选：
                  {agentOptions.map((a) => (
                    <button
                      key={a.id}
                      type="button"
                      className="mcp-agent-chip"
                      onClick={() => {
                        const ids = new Set(parseAgentIds(form.attach_agent_ids_text));
                        ids.add(a.id);
                        setForm((p) => ({ ...p, attach_agent_ids_text: [...ids].join("\n") }));
                      }}
                      disabled={busy}
                    >
                      {a.id}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
          </div>

          <div className="btn-row settings-actions">
            <button className="btn" type="submit" disabled={busy}>
              {busy ? <CircleNotch size={16} className="spin" /> : <FloppyDisk size={16} />}
              保存
            </button>
            <button className="btn ghost" type="button" onClick={() => void onTest()} disabled={busy || !selectedId}>
              {busy ? <CircleNotch size={16} className="spin" /> : <Plugs size={16} />}
              测试并同步工具
            </button>
            <button className="btn ghost" type="button" onClick={() => void onRefresh()} disabled={busy || !selectedId}>
              <ArrowsClockwise size={16} />
              刷新
            </button>
            {selectedId ? (
              <button className="btn ghost danger-btn" type="button" onClick={() => void onDelete()} disabled={busy}>
                <Trash size={16} />
                删除
              </button>
            ) : null}
          </div>

          {selected?.cached_tools?.length ? (
            <div className="mcp-tools">
              <div className="field-hint" style={{ marginBottom: 8 }}>
                已缓存 {selected.cached_tools.length} 个工具
                {selected.last_synced_at ? ` · 同步于 ${new Date(selected.last_synced_at).toLocaleString()}` : ""}
              </div>
              <McpToolList tools={selected.cached_tools} />
            </div>
          ) : null}
        </form>
      </div>
    </div>
  );
}

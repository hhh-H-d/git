export interface SubagentSummary {
  id: string;
  name: string;
  description: string;
  delegate_tool_name?: string | null;
}

export interface AgentSummary {
  id: string;
  name: string;
  description: string;
  tools: string[];
  subagents: string[];
  subagent_details: SubagentSummary[];
  runtime_tools: string[];
  delegate_tool_name?: string | null;
  is_subagent: boolean;
  skills: string[];
  tags: string[];
}

export interface ToolSummary {
  name: string;
  description: string;
}

export interface SkillSummary {
  id: string;
  name: string;
  description: string;
}

export interface LLMSettings {
  openai_base_url: string;
  llm_model: string;
  openai_temperature: number;
  thinking_enabled: boolean;
  stream_enabled: boolean;
  api_key_configured: boolean;
  api_key_masked: string;
  source: string;
}

export interface MCPToolInfo {
  name: string;
  description: string;
  input_schema?: Record<string, unknown>;
  qualified_name: string;
}

export interface MCPServer {
  id: string;
  name: string;
  enabled: boolean;
  transport: "stdio" | "sse" | "streamable_http";
  command: string;
  args: string[];
  env: Record<string, string>;
  url: string;
  headers: Record<string, string>;
  timeout: number;
  verify_ssl?: boolean;
  attach_to_agents: boolean;
  attach_agent_ids: string[];
  native_tool_names: boolean;
  tool_prefix: string;
  cached_tools: MCPToolInfo[];
  tool_count: number;
  last_error: string;
  last_synced_at: string | null;
}

export interface ChatDialogueEvent {
  kind: string;
  message?: string;
  stage?: string;
  payload?: {
    role?: string;
    content?: string;
    agent?: string;
    tool_name?: string;
    status?: string;
    tool_call_id?: string;
  };
}

export interface AgentStep {
  type: "thinking" | "tool_call" | "tool_result" | "text" | "subagent" | string;
  content?: string;
  tool?: string;
  args?: Record<string, unknown>;
  call_id?: string;
  status?: string;
  steps?: AgentStep[];
  streaming?: boolean;
}

export interface ChatHistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequestBody {
  message: string;
  workspace?: string;
  history?: ChatHistoryMessage[];
}

export interface ChatStreamEvent {
  event: string;
  agent_id?: string;
  thread_id?: string;
  message?: string;
  content?: string;
  step?: AgentStep;
  steps?: AgentStep[];
  status?: string;
}

export interface ChatStreamResult {
  agent_id: string;
  message: string;
  status: string;
  steps?: AgentStep[];
}

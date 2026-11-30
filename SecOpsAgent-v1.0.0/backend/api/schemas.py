"""API 请求/响应模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SubagentSummary(BaseModel):
    id: str
    name: str
    description: str = ""
    delegate_tool_name: str | None = None


class AgentSummary(BaseModel):
    id: str
    name: str
    description: str = ""
    tools: list[str] = Field(default_factory=list)
    subagents: list[str] = Field(default_factory=list)
    subagent_details: list[SubagentSummary] = Field(default_factory=list)
    runtime_tools: list[str] = Field(default_factory=list)
    delegate_tool_name: str | None = None
    is_subagent: bool = False
    skills: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class ToolSummary(BaseModel):
    name: str
    description: str = ""


class SkillSummary(BaseModel):
    id: str
    name: str
    description: str = ""


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str
    workspace: str = ""
    history: list[ChatHistoryMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    agent_id: str
    message: str
    status: str = "completed"


class OpsRunRequest(BaseModel):
    request: str = Field(description="运营任务描述")
    workspace: str = Field(
        default="",
        description="留空则使用 data/workspaces/{job_id}",
    )
    label: str = "secops-target"
    agent_id: str = "网络安全运营经理"


class HealthResponse(BaseModel):
    status: str = "ok"
    agents: int = 0
    tools: int = 0
    db: str = "sqlite"


class LLMSettingsResponse(BaseModel):
    openai_base_url: str
    llm_model: str
    openai_temperature: float = 0.2
    thinking_enabled: bool = False
    stream_enabled: bool = True
    api_key_configured: bool = False
    api_key_masked: str = ""
    source: str = "env"


class LLMSettingsUpdate(BaseModel):
    openai_base_url: str | None = None
    llm_model: str | None = None
    openai_temperature: float | None = None
    thinking_enabled: bool | None = None
    stream_enabled: bool | None = None
    openai_api_key: str | None = Field(
        default=None,
        description="留空表示保留已有 Key；配合 clear_api_key 可清空",
    )
    clear_api_key: bool = False


class LLMTestRequest(BaseModel):
    openai_base_url: str | None = None
    llm_model: str | None = None
    openai_temperature: float | None = None
    thinking_enabled: bool | None = None
    stream_enabled: bool | None = None
    openai_api_key: str | None = None


class LLMTestResponse(BaseModel):
    ok: bool = True
    model: str = ""
    base_url: str = ""
    reply: str = ""


class CredentialsResponse(BaseModel):
    quake_api_key_configured: bool = False
    quake_api_key_masked: str = ""
    hunter_api_key_configured: bool = False
    hunter_api_key_masked: str = ""
    fofa_email_configured: bool = False
    fofa_email_masked: str = ""
    fofa_api_key_configured: bool = False
    fofa_api_key_masked: str = ""
    authorized_domain: str = "sctbc.net"


class CredentialsUpdate(BaseModel):
    quake_api_key: str | None = Field(
        default=None,
        description="留空表示保留已有 Key；配合 clear_* 可清空",
    )
    hunter_api_key: str | None = None
    fofa_email: str | None = None
    fofa_api_key: str | None = None
    clear_quake_api_key: bool = False
    clear_hunter_api_key: bool = False
    clear_fofa_email: bool = False
    clear_fofa_api_key: bool = False


class JobSummary(BaseModel):
    id: str
    agent_id: str = ""
    label: str = ""
    request: str = ""
    workspace: str = ""
    status: str = ""
    report_path: str | None = None
    findings_path: str | None = None
    summary_path: str | None = None
    error: str | None = None
    created_at: str | None = None
    finished_at: str | None = None


class OpsEventSummary(BaseModel):
    id: int
    kind: str
    message: str = ""
    stage: str | None = None
    payload_json: str | None = None
    created_at: str | None = None


class ArtifactSummary(BaseModel):
    id: str
    job_id: str | None = None
    name: str = ""
    type: str = ""
    mime_type: str = ""
    storage_key: str = ""
    size_bytes: int = 0
    created_at: str | None = None


class JobDetail(JobSummary):
    report: str = ""
    summary_json: str | None = None
    scope_json: str | None = None
    evidence_json: str | None = None
    events: list[OpsEventSummary] = Field(default_factory=list)
    artifacts: list[ArtifactSummary] = Field(default_factory=list)

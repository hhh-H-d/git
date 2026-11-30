"""MCP 客户端：stdio / SSE / Streamable HTTP。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from mcp_hub.models import MCPServerConfig, MCPToolInfo

_API_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def sanitize_api_tool_name(name: str, *, max_length: int = 128) -> str:
    """规范为 OpenAI / DeepSeek 等 API 接受的 tool 名（仅 ASCII 字母数字 _ -）。"""
    ascii_parts: list[str] = []
    for ch in name:
        if ch.isascii() and (ch.isalnum() or ch in "_-"):
            ascii_parts.append(ch)
        else:
            ascii_parts.append("_")
    stem = re.sub(r"_+", "_", "".join(ascii_parts)).strip("_-")

    if name == stem and _API_TOOL_NAME_PATTERN.match(stem):
        return stem[:max_length]

    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    if not stem:
        sanitized = f"tool_{digest}"
    else:
        if stem[0].isdigit():
            stem = f"t_{stem}"
        sanitized = f"{stem}_{digest}"
    return sanitized[:max_length]


def is_valid_api_tool_name(name: str) -> bool:
    return bool(_API_TOOL_NAME_PATTERN.match(name))


def format_mcp_error(exc: BaseException) -> str:
    """展开 TaskGroup / ExceptionGroup，返回可读根因。"""
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return str(exc) or "MCP 连接超时，请检查 URL、Headers 与网络"
    if isinstance(exc, BaseExceptionGroup):
        parts = [format_mcp_error(sub) for sub in exc.exceptions]
        detail = "; ".join(p for p in parts if p)
        if detail:
            return detail
    if isinstance(exc, RuntimeError) and exc.__cause__:
        nested = format_mcp_error(exc.__cause__)
        if nested:
            return nested
    message = str(exc).strip()
    cause = exc.__cause__ or exc.__context__
    if cause and cause is not exc and str(cause).strip() not in message:
        cause_text = format_mcp_error(cause) if isinstance(cause, BaseExceptionGroup) else str(cause).strip()
        if cause_text and cause_text != message:
            return f"{message} · {cause_text}" if message else cause_text
    if "CERTIFICATE_VERIFY_FAILED" in message or "certificate verify failed" in message.lower():
        return (
            f"{message}。"
            " 内网/自签 HTTPS 可在 MCP 配置中关闭「校验 SSL 证书」。"
        )
    return message or exc.__class__.__name__


def _session_timeout(server: MCPServerConfig) -> float:
    return max(5.0, float(server.timeout or 60))


def run_coro(coro: Any, *, timeout: float | None = None) -> Any:
    """在同步上下文安全执行协程（兼容已有事件循环）。"""
    budget = float(timeout or 90.0)

    async def _wrapped() -> Any:
        return await coro

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(asyncio.wait_for(_wrapped(), timeout=budget))

    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(asyncio.run, asyncio.wait_for(_wrapped(), timeout=budget))
        try:
            return future.result(timeout=budget + 5)
        except concurrent.futures.TimeoutError as exc:
            raise TimeoutError(f"MCP 操作超时（{budget:g}s）") from exc


def _result_to_text(result: Any) -> str:
    if result is None:
        return ""
    content = getattr(result, "content", None)
    if not content:
        is_error = getattr(result, "isError", False)
        return json.dumps({"isError": bool(is_error)}, ensure_ascii=False)
    parts: list[str] = []
    for block in content:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
        else:
            data = getattr(block, "data", None)
            if data is not None:
                parts.append(json.dumps(data, ensure_ascii=False, default=str))
            else:
                parts.append(str(block))
    joined = "\n".join(parts).strip()
    if getattr(result, "isError", False):
        return f"[MCP Error]\n{joined}"
    return joined


def _http_client_factory(server: MCPServerConfig) -> Callable[..., Any]:
    """为 SSE 等传输构造 httpx2 客户端工厂。"""
    import httpx2

    verify = bool(server.verify_ssl)
    extra_headers = dict(server.headers or {})
    timeout_sec = float(server.timeout or 60)

    def factory(
        headers: dict[str, str] | None = None,
        timeout: Any | None = None,
        auth: Any | None = None,
    ) -> Any:
        merged = {**extra_headers, **(headers or {})}
        client_timeout = timeout or httpx2.Timeout(timeout_sec, read=max(timeout_sec, 300.0))
        return httpx2.AsyncClient(
            headers=merged,
            timeout=client_timeout,
            auth=auth,
            verify=verify,
            follow_redirects=True,
        )

    return factory


@asynccontextmanager
async def open_session(server: MCPServerConfig) -> AsyncIterator[Any]:
    """打开 MCP ClientSession。"""
    from mcp import ClientSession

    transport = server.transport
    if transport == "stdio":
        from mcp import StdioServerParameters
        from mcp.client.stdio import stdio_client

        command = (server.command or "").strip()
        if not command:
            raise ValueError("stdio 模式需要配置 command")
        params = StdioServerParameters(
            command=command,
            args=list(server.args or []),
            env=dict(server.env) if server.env else None,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
        return

    if transport == "sse":
        from mcp.client.sse import sse_client

        url = (server.url or "").strip()
        if not url:
            raise ValueError("sse 模式需要配置 url")
        async with sse_client(
            url,
            headers=dict(server.headers or {}),
            httpx_client_factory=_http_client_factory(server),
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
        return

    if transport == "streamable_http":
        import httpx2
        from mcp.client.streamable_http import streamable_http_client

        url = (server.url or "").strip()
        if not url:
            raise ValueError("streamable_http 模式需要配置 url")
        headers = dict(server.headers or {})
        timeout_sec = _session_timeout(server)
        timeout = httpx2.Timeout(
            timeout_sec,
            connect=min(15.0, timeout_sec),
            read=timeout_sec,
            write=timeout_sec,
            pool=timeout_sec,
        )
        async with httpx2.AsyncClient(
            headers=headers,
            timeout=timeout,
            verify=bool(server.verify_ssl),
            follow_redirects=True,
        ) as http_client:
            async with streamable_http_client(url, http_client=http_client) as streams:
                read, write = streams[0], streams[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
        return

    raise ValueError(f"不支持的 MCP transport: {transport}")


def resolve_tool_prefix(server: MCPServerConfig) -> str:
    prefix = (server.tool_prefix or "").strip()
    if prefix:
        return prefix if prefix.endswith("_") else f"{prefix}_"
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in server.id)
    return f"mcp_{safe}_"


def qualify_tool_name(
    server: MCPServerConfig,
    tool_name: str,
    taken: set[str] | None = None,
) -> str:
    if server.native_tool_names:
        raw = tool_name
    else:
        raw = f"{resolve_tool_prefix(server)}{tool_name}"
    base = sanitize_api_tool_name(raw)
    if not taken:
        return base
    candidate = base
    n = 2
    while candidate in taken:
        suffix = f"_{n}"
        trim = max(1, 128 - len(suffix))
        candidate = sanitize_api_tool_name(raw, max_length=trim) + suffix
        n += 1
    return candidate


async def list_tools_async(server: MCPServerConfig) -> list[MCPToolInfo]:
    timeout = _session_timeout(server)

    async def _inner() -> list[MCPToolInfo]:
        async with open_session(server) as session:
            result = await session.list_tools()
            tools: list[MCPToolInfo] = []
            taken: set[str] = set()
            for tool in result.tools or []:
                schema = getattr(tool, "inputSchema", None) or {}
                if not isinstance(schema, dict):
                    schema = {}
                qualified = qualify_tool_name(server, tool.name, taken)
                taken.add(qualified)
                tools.append(
                    MCPToolInfo(
                        name=tool.name,
                        description=tool.description or "",
                        input_schema=schema,
                        qualified_name=qualified,
                    )
                )
            return tools

    try:
        return await asyncio.wait_for(_inner(), timeout=timeout)
    except TimeoutError as exc:
        raise TimeoutError(
            f"MCP 连接超时（{timeout:g}s）。请确认已保存配置，并检查 URL / Headers（格式：X-QuakeToken=你的token）。"
        ) from exc


async def call_tool_async(
    server: MCPServerConfig,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
) -> str:
    timeout = _session_timeout(server)

    async def _inner() -> str:
        async with open_session(server) as session:
            result = await session.call_tool(tool_name, arguments=arguments or {})
            return _result_to_text(result)

    try:
        return await asyncio.wait_for(_inner(), timeout=timeout)
    except TimeoutError as exc:
        raise TimeoutError(f"MCP 工具调用超时（{timeout:g}s）") from exc


def list_tools(server: MCPServerConfig) -> list[MCPToolInfo]:
    budget = _session_timeout(server) + 15
    try:
        return run_coro(list_tools_async(server), timeout=budget)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(format_mcp_error(exc)) from exc


def call_tool(
    server: MCPServerConfig,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
) -> str:
    budget = _session_timeout(server) + 15
    try:
        return run_coro(call_tool_async(server, tool_name, arguments), timeout=budget)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(format_mcp_error(exc)) from exc


def test_connection(server: MCPServerConfig) -> dict[str, Any]:
    tools = list_tools(server)
    return {
        "ok": True,
        "server_id": server.id,
        "name": server.name,
        "transport": server.transport,
        "tool_count": len(tools),
        "tools": [t.model_dump() for t in tools],
    }

"""系统设置路由：OpenAI 兼容模型、测绘凭据等。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from api.schemas import (
    CredentialsResponse,
    CredentialsUpdate,
    LLMSettingsResponse,
    LLMSettingsUpdate,
    LLMTestRequest,
    LLMTestResponse,
)
from db.app_settings import as_dict as app_config_dict, get_app_config
from db.credentials import public_credentials, save_credentials
from llm.runtime_config import (
    get_llm_config,
    public_llm_config,
    resolve_for_test,
    save_llm_config,
)
from llm.service import LLMService

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/llm", response_model=LLMSettingsResponse)
def get_llm_settings():
    return LLMSettingsResponse(**public_llm_config())


@router.put("/llm", response_model=LLMSettingsResponse)
def update_llm_settings(body: LLMSettingsUpdate):
    try:
        cfg = save_llm_config(
            openai_api_key=body.openai_api_key,
            openai_base_url=body.openai_base_url,
            llm_model=body.llm_model,
            openai_temperature=body.openai_temperature,
            thinking_enabled=body.thinking_enabled,
            stream_enabled=body.stream_enabled,
            clear_api_key=body.clear_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return LLMSettingsResponse(**public_llm_config(cfg))


@router.post("/llm/test", response_model=LLMTestResponse)
def test_llm_settings(body: LLMTestRequest):
    cfg = resolve_for_test(
        openai_api_key=body.openai_api_key,
        openai_base_url=body.openai_base_url,
        llm_model=body.llm_model,
        openai_temperature=body.openai_temperature,
        thinking_enabled=body.thinking_enabled,
        stream_enabled=body.stream_enabled,
    )
    try:
        result = LLMService().test_connection(cfg)
        return LLMTestResponse(**result)
    except Exception as exc:  # noqa: BLE001 — surface provider errors to UI
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/credentials", response_model=CredentialsResponse)
def get_credentials_settings():
    return CredentialsResponse(**public_credentials())


@router.put("/credentials", response_model=CredentialsResponse)
def update_credentials_settings(body: CredentialsUpdate):
    try:
        cfg = save_credentials(
            quake_api_key=body.quake_api_key,
            hunter_api_key=body.hunter_api_key,
            fofa_email=body.fofa_email,
            fofa_api_key=body.fofa_api_key,
            clear_quake_api_key=body.clear_quake_api_key,
            clear_hunter_api_key=body.clear_hunter_api_key,
            clear_fofa_email=body.clear_fofa_email,
            clear_fofa_api_key=body.clear_fofa_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CredentialsResponse(**public_credentials(cfg))


@router.get("")
def get_all_settings():
    return {
        "llm": public_llm_config(get_llm_config()),
        "credentials": public_credentials(),
        "app": app_config_dict(get_app_config()),
    }

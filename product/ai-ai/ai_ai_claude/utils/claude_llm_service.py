# -*- coding: utf-8 -*-

from odoo import _
from odoo.exceptions import UserError

from odoo.addons.ai.utils.llm_api_service import LLMApiService
from odoo.addons.ai.utils.llm_providers import check_model_depreciation
from odoo.addons.ai.utils.ai_logging import api_call_logging

import json
import os
import time
import requests
import logging

_logger = logging.getLogger(__name__)

# -- Claude model catalogue -------------------------------------------------

# Hardcoded fallback used when the API is unreachable or no key is set yet.
CLAUDE_MODELS_FALLBACK = [
    ("claude-sonnet-4-20250514", "Claude Sonnet 4"),
    ("claude-opus-4-20250514", "Claude Opus 4"),
    ("claude-3-5-haiku-20241022", "Claude 3.5 Haiku"),
]

# Simple in-memory cache: {"models": [...], "fetched_at": float}
_models_cache = {"models": None, "fetched_at": 0.0}
_CACHE_TTL = 86400  # 24 hours

_CLAUDE_BASE_URL = "https://api.anthropic.com/v1"


def _fetch_models_from_api(env):
    """Call ``GET /v1/models`` and return a list of ``(id, display_name)`` tuples.

    Pages through the full result set (up to 1 000 per page).
    Returns *None* on any failure so the caller can fall back.
    """
    try:
        api_key = get_claude_api_key(env)
    except:
        return None
    
    headers = {
        "x-api-key": api_key,
        "anthropic-version": get_anthropic_version(),
    }
    base_url = f"{_CLAUDE_BASE_URL}/models"
    
    models = []
    after_id = None
    try:
        while True:
            params = {"limit": 1000}
            
            if after_id:
                params["after_id"] = after_id
            
            resp = requests.get(base_url, headers=headers, params=params, timeout=10)
            resp.raise_for_status()
            
            payload = resp.json()
            
            for m in payload.get("data") or []:
                models.append((m["id"], m["display_name"]))
            
            if not payload.get("has_more"):
                break
            
            after_id = payload.get("last_id")
            
    except Exception:
        _logger.warning("ai_ai_claude: failed to fetch models from Anthropic API, using fallback list.", exc_info=True)
        return None
    
    return models or None


def get_claude_models(env):
    """Return the current list of Claude ``(id, display_name)`` tuples.

    Tries the live API first (cached for 24 h), falls back to a hardcoded
    list when the API is unavailable or no key is configured.
    """
    now = time.time()
    if _models_cache["models"] is not None and now - _models_cache["fetched_at"] < _CACHE_TTL:
        return _models_cache["models"]
    
    fetched = _fetch_models_from_api(env)
    if fetched:
        _models_cache["models"] = fetched
        _models_cache["fetched_at"] = now
        return fetched
    
    # Return cached even if stale, otherwise fallback.
    if _models_cache["models"] is not None:
        return _models_cache["models"]
    
    return list(CLAUDE_MODELS_FALLBACK)


def get_claude_model_ids(env):
    """Return a set of all known Claude model identifiers."""
    return {m[0] for m in get_claude_models(env)}


def is_claude_model(env, llm_model):
    """Return True if *llm_model* is a known Claude model identifier."""
    return llm_model in get_claude_model_ids(env)


def get_anthropic_version():
    return "2023-06-01"


def get_claude_api_key(env):
    if api_key := env["ir.config_parameter"].sudo().get_param("ai.claude_key"):
        return api_key
    raise UserError(_("No API key set for Anthropic Claude"))


def _merge_consecutive_messages(messages):
    """Merge consecutive messages that share the same role.

    The Anthropic Messages API requires strictly alternating user / assistant
    messages.  When Odoo's tool-call loop appends several ``tool_result``
    user messages in a row, this function collapses them into one user
    message with multiple content blocks.
    """
    if not messages:
        return messages
    
    merged = [messages[0]]
    for msg in messages[1:]:
        if msg["role"] == merged[-1]["role"]:
            prev_content = merged[-1]["content"]
            curr_content = msg["content"]
            
            if isinstance(prev_content, str):
                prev_content = [{"type": "text", "text": prev_content}]
            
            if isinstance(curr_content, str):
                curr_content = [{"type": "text", "text": curr_content}]
            
            merged[-1] = {
                "role": msg["role"],
                "content": prev_content + curr_content,
            }
        
        else:
            merged.append(msg)
    
    return merged


# ---------------------------------------------------------------------------
# ClaudeLLMApiService
# ---------------------------------------------------------------------------

class ClaudeLLMApiService(LLMApiService):
    """LLM API service implementation for Anthropic Claude."""
    
    def __init__(self, env):
        # Initialise directly – the parent __init__ raises for unknown providers.
        self.provider = "claude"
        self.base_url = _CLAUDE_BASE_URL
        self.env = env
    
    # -- authentication ------------------------------------------------------
    
    def _get_base_headers(self):
        return {
            "Content-Type": "application/json",
            "x-api-key": get_claude_api_key(self.env),
            "anthropic-version": get_anthropic_version(),
        }
    
    # -- embeddings (delegate to OpenAI) -------------------------------------
    
    def get_embedding(self, *args, **kwargs):
        """Claude has no embedding API – transparently delegate to OpenAI."""
        openai_service = LLMApiService(self.env, provider="openai")
        return openai_service.get_embedding(*args, **kwargs)
    
    # -- LLM request dispatch ------------------------------------------------
    
    def _request_llm(self, *args, **kwargs):
        model = kwargs.get("llm_model") or args[0]
        check_model_depreciation(self.env, model)
        return self._request_llm_claude(*args, **kwargs)
    
    # -- Claude Messages API -------------------------------------------------
    
    def _request_llm_claude(
        self, llm_model, system_prompts, user_prompts, tools=None,
        files=None, schema=None, temperature=0.2, inputs=(), web_grounding=False,
    ):
        """Build and send a request to the Anthropic Claude Messages API.

        Returns the standard 3-tuple used throughout the Odoo AI module::

            (responses: list[str], to_call: list[tuple], next_inputs: list[dict])
        """
        if web_grounding:
            raise NotImplementedError("Claude does not support native web search")
        
        # -- system prompt ---------------------------------------------------
        system = [{"type": "text", "text": p} for p in system_prompts if p]
        
        if schema:
            system.append({
                "type": "text",
                "text": (
                    "You MUST respond with valid JSON that strictly conforms to "
                    "the following JSON schema. Output ONLY the raw JSON object "
                    "with no additional text, no markdown code fences, and no "
                    "explanation.\n\nJSON Schema:\n"
                    + json.dumps(schema, indent=2)
                ),
            })
        
        # -- user content ----------------------------------------------------
        user_content = [{"type": "text", "text": p} for p in user_prompts if p]
        
        if files:
            for file in files:
                mimetype = file["mimetype"]
                value = file["value"]
                if mimetype == "text/plain":
                    user_content.append({"type": "text", "text": value})
                elif mimetype == "application/pdf":
                    user_content.append({
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": value,
                        },
                    })
                elif mimetype.startswith("image/"):
                    user_content.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": mimetype,
                            "data": value,
                        },
                    })
        
        # -- messages (inputs = accumulated conversation) --------------------
        messages = list(inputs) if inputs else []
        if user_content:
            messages.append({"role": "user", "content": user_content})
        
        messages = _merge_consecutive_messages(messages)
        
        # filter empty content
        for message in messages:
            message['content'] = [c for c in message['content'] if c.get('type') != 'text' or c.get('text')]
        
        # -- request body ----------------------------------------------------
        body = {
            "model": llm_model,
            "max_tokens": 8192,
            "temperature": temperature,
            "messages": messages,
        }
        if system:
            body["system"] = system
        
        if tools:
            body["tools"] = [
                {
                    "name": tool_name,
                    "description": tool_description,
                    "input_schema": tool_parameter_schema,
                }
                for tool_name, (tool_description, __, __, tool_parameter_schema)
                in tools.items()
            ]
        
        # -- send ------------------------------------------------------------
        with api_call_logging(messages, tools) as record_response:
            response, to_call, next_inputs, token_usage = (
                self._request_llm_claude_helper(body, tools, inputs)
            )
            if record_response:
                record_response(to_call, response, token_usage)
            return response, to_call, next_inputs
    
    def _request_llm_claude_helper(self, body, tools=None, inputs=()):
        """Send the request and parse the Anthropic Claude response."""
        llm_response = self._request(
            method="post",
            endpoint="/messages",
            headers=self._get_base_headers(),
            body=body,
            timeout=60,
        )
        
        to_call = []
        response = []
        next_inputs = list(inputs or ())
        
        content_blocks = llm_response.get("content") or []
        has_tool_calls = any(block.get("type") == "tool_use" for block in content_blocks)
        
        assistant_content = []
        for block in content_blocks:
            block_type = block.get("type")
            
            if block_type == "tool_use":
                to_call.append((
                    block.get("name", ""),
                    block.get("id", ""),
                    block.get("input", {}),
                ))
                assistant_content.append(block)
            
            elif block_type == "text":
                if not has_tool_calls:
                    if text := block.get("text", "").strip():
                        response.append(text)
                assistant_content.append(block)
        
        # Keep the assistant turn in history for the next round.
        if has_tool_calls and assistant_content:
            next_inputs.append({
                "role": "assistant",
                "content": assistant_content,
            })
        
        token_usage = {}
        if usage := llm_response.get("usage"):
            token_usage["input_tokens"] = usage.get("input_tokens", 0)
            token_usage["cached_tokens"] = usage.get("cache_read_input_tokens", 0)
            token_usage["output_tokens"] = usage.get("output_tokens", 0)
        
        return response, to_call, next_inputs, token_usage
    
    # -- tool-call results ---------------------------------------------------
    
    def _build_tool_call_response(self, tool_call_id, return_value):
        return {
            "role": "user",
            "content": [{
                "type": "tool_result",
                "tool_use_id": tool_call_id,
                "content": str(return_value),
            }],
        }
    
    # -- input format conversion ---------------------------------------------
    
    def _request_llm_silent(
        self, llm_model, system_prompts, user_prompts,
        tools=None, files=None, schema=None, temperature=0.2,
        inputs=None, web_grounding=False,
    ):
        """Override to convert Odoo/OpenAI-format inputs to Claude format
        before entering the tool-call loop."""
        if inputs:
            inputs = [
                {
                    "role": i["role"],
                    "content": [{"type": "text", "text": i["content"]}],
                }
                if isinstance(i.get("content"), str) else i
                for i in inputs
            ]
        
        return super()._request_llm_silent(
            llm_model, system_prompts, user_prompts,
            tools=tools, files=files, schema=schema,
            temperature=temperature, inputs=inputs,
            web_grounding=web_grounding,
        )
    
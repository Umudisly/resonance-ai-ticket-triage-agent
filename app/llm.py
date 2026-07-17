"""Provider-agnostic chat-model and embeddings factory.

Every Monk Technologies project imports `get_chat_model()` and `get_embeddings()`
from here. Swap Bedrock <-> Vertex by changing `MONK_MODEL` / `MONK_EMBEDDINGS`
in `.env`. Set either to `fake` to use the offline `FakeMonkChatModel` /
`FakeMonkEmbeddings` for local dry-runs without cloud credentials.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings

from app._fake_llm import (
    FakeMonkChatModel,
    FakeMonkEmbeddings,
    fake_chat_model,
    fake_embeddings,
    is_fake_chat_model,
    is_fake_embeddings,
)

DEFAULT_MODEL = "bedrock_converse:openai.gpt-oss-120b-1:0"
DEFAULT_EMBEDDINGS = "bedrock:amazon.titan-embed-text-v2:0"


def _resolved_chat_name(name: str | None) -> str:
    return (name or os.getenv("MONK_MODEL") or DEFAULT_MODEL).strip()


def _resolved_embedding_name(name: str | None) -> str:
    return (name or os.getenv("MONK_EMBEDDINGS") or DEFAULT_EMBEDDINGS).strip()


@lru_cache(maxsize=4)
def get_chat_model(name: str | None = None, **kwargs: Any):
    """Return a LangChain chat model. Reads `MONK_MODEL` when name is None.

    If `MONK_MODEL=fake` (the offline-demo default) we return a deterministic
    `FakeMonkChatModel`; otherwise we hand off to `init_chat_model`.
    """
    resolved = _resolved_chat_name(name)
    if is_fake_chat_model(resolved):
        return fake_chat_model(**kwargs)

    # Vertex Model Armor (VERTEX_MODEL_ARMOR_POLICY) is configured on the GCP side — out of scope here.
    guardrail_id = os.getenv("BEDROCK_GUARDRAIL_ID", "").strip()
    if guardrail_id and resolved.startswith("bedrock"):
        guardrail_version = os.getenv("BEDROCK_GUARDRAIL_VERSION", "DRAFT")
        kwargs = {
            **kwargs,
            "guardrails": {
                "guardrailIdentifier": guardrail_id,
                "guardrailVersion": guardrail_version,
                "trace": "enabled",
            },
        }

    return init_chat_model(resolved, **kwargs)


@lru_cache(maxsize=4)
def get_embeddings(name: str | None = None, **kwargs: Any):
    """Return a LangChain embeddings model. Reads `MONK_EMBEDDINGS` when name is None.

    If `MONK_EMBEDDINGS=fake` we return deterministic hashed 1024-dim vectors so
    pgvector ingest + search work without a real embeddings API. Otherwise we
    defer to `init_embeddings`.
    """
    resolved = _resolved_embedding_name(name)
    if is_fake_embeddings(resolved):
        return fake_embeddings(**kwargs)
    return init_embeddings(resolved, **kwargs)


def extract_text_content(content) -> str:
    """Extract plain text from an AI message's content field.

    Reasoning models (e.g. Bedrock Converse with OpenAI o-series) return content
    as a list of typed blocks rather than a plain string.  This helper normalises
    both forms to a single string containing only the 'text' portions.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    parts.append(block["text"])
                elif "text" in block and block.get("type") not in ("reasoning_content", "tool_use"):
                    parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


__all__ = [
    "DEFAULT_EMBEDDINGS",
    "DEFAULT_MODEL",
    "FakeMonkChatModel",
    "FakeMonkEmbeddings",
    "extract_text_content",
    "get_chat_model",
    "get_embeddings",
]

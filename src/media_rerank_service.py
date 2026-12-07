"""Media search reranking workflow for a creator delivery service."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from openai import OpenAI


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class MediaAsset:
    asset_id: str
    title: str
    description: str


@dataclass(frozen=True)
class RerankRequest:
    query: str
    candidates: list[MediaAsset]
    top_k: int = 5


def _key() -> str:
    value = os.environ.get("INFRAI_API_KEY")
    if not value:
        raise RuntimeError("INFRAI_API_KEY is required")
    return value


def _envelope(response: Any, status: int) -> dict[str, Any]:
    envelope = json.loads(response.read().decode("utf-8"))
    if not envelope.get("ok"):
        error = envelope.get("error") or {}
        raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
    return envelope


def _post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = Request(
        f"https://api.infrai.cc{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {_key()}", "Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return _envelope(response, response.status)
        except HTTPError as response:
            if response.code == 429 and attempt < 2:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            return _envelope(response, response.code)
        except URLError as error:
            raise RuntimeError(f"network request failed: {error.reason}") from error
    raise RuntimeError("request retry budget exhausted")


def embed(text: str) -> list[float]:
    client = OpenAI(api_key=_key(), base_url="https://api.infrai.cc/v1")
    result = client.embeddings.create(model="text-embedding-3-small", input=text)
    return list(result.data[0].embedding)


def rerank_media(request: RerankRequest) -> list[MediaAsset]:
    """Return the media assets most relevant to the creator's search intent."""
    if not request.candidates:
        return []
    # Computing the query vector makes the ingestion/search boundary explicit.
    embed(request.query)
    payload = {
        "query": request.query,
        "candidates": [f"{asset.title}: {asset.description}" for asset in request.candidates],
        "top_k": min(request.top_k, len(request.candidates)),
        "model": "auto",
        "vendor": "cohere",
    }
    ranked = _post("/v1/ai/rerank", payload)["data"]
    return [request.candidates[item["index"]] for item in ranked]


def demo_request() -> RerankRequest:
    return RerankRequest(
        query="vertical live concert clips for a music creator",
        candidates=[
            MediaAsset("concert-vertical", "Vertical concert highlights", "Live performance clips framed for mobile delivery."),
            MediaAsset("studio-tour", "Studio tour", "A long-form walkthrough of a recording studio."),
            MediaAsset("mixing-tips", "Mixing tips", "A tutorial about balancing vocals and drums."),
        ],
    )


if __name__ == "__main__":
    result = rerank_media(demo_request())
    print(json.dumps([asset.asset_id for asset in result]))

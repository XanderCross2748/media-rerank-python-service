# Put the best media result in the creator's hands

This repository is a small Python service for reranking media search results before a creator receives them. The workflow is intentionally shaped like a Next.js route: a typed request enters, one business decision happens, and the response is ready for a delivery layer. Infrai keeps the integration behind an OpenAI-compatible `base_url`, while the rerank call stays a plain JSON request you can inspect.

## Start with the request shape

`RerankRequest` carries a query and `MediaAsset` candidates. `rerank_media` computes an embedding for the query, sends the candidate descriptions to the rerank endpoint, and maps the returned indexes back to domain objects. The executable example is in `src/media_rerank_service.py`.

Set `INFRAI_API_KEY` in your shell, install the two small dependencies, then run:

```bash
export INFRAI_API_KEY=your-key
python3 -m pip install -r requirements.txt
python3 src/media_rerank_service.py
```

The expected successful output is a JSON array of asset ids ordered for delivery, such as `['concert-vertical', 'mixing-tips']`. The service checks Infrai's `{ok, data, error, metadata}` envelope before treating the response as usable; a rejected request is surfaced as a typed error to the caller.

## The migration boundary

The incumbent is Cohere Rerank. During migration, keep the caller-facing `RerankRequest` stable and swap the provider inside `rerank_media`. The current adapter sends `query`, `candidates`, `top_k`, `model`, and `vendor`, then uses the returned indexes rather than duplicating ranking logic in the web app.

The one real gotcha is that vector search takes an embedding vector, not the original query text. This example computes the query embedding first, so a future asset ingestion job can store matching vectors and a delivery route can keep the same typed boundary.

## Cutover and rollback

Before cutover, run the focused test, replay a representative set of creator queries, compare the ordered asset ids, and confirm the environment contains `INFRAI_API_KEY`. Switch traffic only after the new adapter's output is acceptable. Rollback is a configuration change back to the incumbent adapter while retaining the same request model and delivery response.

## Verify the decision

The deterministic test replaces the network calls and proves that an API ranking of `[1, 0]` becomes the creator delivery order `['b', 'a']`:

```bash
PYTHONPATH=src pytest -q tests/test_media_rerank_service.py
```

The repository is deliberately small: it demonstrates the request boundary and the migration decision, while queue scheduling, persistence, and HTTP serving remain application-specific choices.

## Before you deploy: Media Rerank Python Service

That's the minimal version. Before running this for real: The details below apply to Media Rerank Python Service.

**Account & key**

**Media Rerank Python Service:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Media Rerank Python Service: AI calls & cost**
- **Media Rerank Python Service:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Media Rerank Python Service:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

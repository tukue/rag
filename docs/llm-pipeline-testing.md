<!--
  SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
  SPDX-License-Identifier: Apache-2.0
-->

# Run and Test the LLM Pipeline

This guide explains how to run, smoke-test, and regression-test the LLM-facing parts of this repository.

It is intentionally focused on the parts of the stack that depend on the language model layer:

- answer generation
- query rewriting
- filter generation
- reflection
- summarization
- VLM calls for image-enabled generation

## What the current repo supports

The main LLM entry point is `src/nvidia_rag/utils/llm.py`.

Current behavior:

- the repo builds chat models through `get_llm(...)`
- `LLMConfig.model_engine` defaults to `nvidia-ai-endpoints`
- the implementation now supports an explicit `openai` engine for the main text LLM path
- the implementation can target NVIDIA-hosted NIMs, self-hosted NIMs, and OpenAI-compatible endpoints for VLM usage

That means the safest way to test OpenAI today is:

1. keep retrieval, embeddings, and reranking unchanged
2. switch only the generation LLM to OpenAI
3. validate the LLM factory first
4. validate the backend with `use_knowledge_base=false`
5. validate full RAG only after vector database dependencies are running

## Relevant code paths

- `src/nvidia_rag/utils/llm.py`: primary LLM factory and streaming helpers
- `src/nvidia_rag/rag_server/main.py`: wires query rewriter, filter generator, and main generation LLMs
- `src/nvidia_rag/utils/summarization.py`: summarization LLM usage
- `src/nvidia_rag/rag_server/vlm.py`: VLM path using an OpenAI-compatible client
- `src/nvidia_rag/utils/configuration.py`: env-backed configuration for model names, URLs, and API keys

## Local setup

Use the unit-test setup already documented in `tests/unit/ci-unittest.md`.

```bash
uv venv
source .venv/bin/activate
uv pip install -e .[all]
uv pip install -r tests/unit/requirements-test.txt
```

If you prefer pip:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[all]
pip install -r tests/unit/requirements-test.txt
```

## OpenAI configuration

The repository supports local `.env` autoload through `src/nvidia_rag/utils/configuration.py`.
Autoload can be disabled by setting `APP_AUTOLOAD_DOTENV=false`.

Keep your real API key only in the repo-root `.env` file. The repo ignores `.env` in git.

Example `.env`:

```bash
APP_LLM_MODELENGINE=openai
APP_LLM_MODELNAME=gpt-4o-mini
APP_LLM_SERVERURL=https://api.openai.com/v1
APP_LLM_APIKEY=your-openai-api-key
```

Optional OpenAI-backed services:

```bash
APP_VLM_MODELNAME=gpt-4o-mini
APP_VLM_SERVERURL=https://api.openai.com/v1
APP_VLM_APIKEY=your-openai-api-key

APP_QUERYREWRITER_MODELNAME=gpt-4o-mini
APP_QUERYREWRITER_SERVERURL=https://api.openai.com/v1
APP_QUERYREWRITER_APIKEY=your-openai-api-key

APP_FILTEREXPRESSIONGENERATOR_MODELNAME=gpt-4o-mini
APP_FILTEREXPRESSIONGENERATOR_SERVERURL=https://api.openai.com/v1
APP_FILTEREXPRESSIONGENERATOR_APIKEY=your-openai-api-key

SUMMARY_LLM=gpt-4o-mini
SUMMARY_LLM_SERVERURL=https://api.openai.com/v1
SUMMARY_LLM_APIKEY=your-openai-api-key

REFLECTION_LLM=gpt-4o-mini
REFLECTION_LLM_SERVERURL=https://api.openai.com/v1
REFLECTION_LLM_APIKEY=your-openai-api-key
```

## Important scope note

This OpenAI customization currently targets the text generation layer first.

What was changed:

- main `get_llm(...)` path supports `APP_LLM_MODELENGINE=openai`
- local `.env` is autoloaded
- unit and live connectivity tests exist for the OpenAI LLM factory

What was not changed:

- embeddings are still on the existing embedding provider path
- retrieval still depends on the configured vector database
- full RAG with `use_knowledge_base=true` still requires Milvus or another configured vector store

## OpenAI pipeline diagram

```mermaid
flowchart LR
    U["User / Test Client"] --> A["RAG API<br>/v1/generate"]
    A --> C["Configuration Loader<br>.env -> os.environ"]
    C --> L["OpenAI Text LLM<br>APP_LLM_*"]
    A --> K{"use_knowledge_base"}
    K -- "false" --> L
    K -- "true" --> R["Retriever + Vector DB<br>Milvus / configured store"]
    R --> L
    A --> Q["Optional Query Rewriter<br>APP_QUERYREWRITER_*"]
    A --> F["Optional Filter Generator<br>APP_FILTEREXPRESSIONGENERATOR_*"]
    A --> S["Optional Summarizer<br>SUMMARY_*"]
    A --> V["Optional VLM<br>APP_VLM_*"]
    L --> O["Response"]
    O --> U
```

Interpretation:

- the shortest OpenAI validation path is `use_knowledge_base=false`
- `use_knowledge_base=true` still requires the retrieval stack
- optional components can be moved to OpenAI independently from the main text LLM

## Fastest local validation loop

Start with the smallest seam first: the LLM factory.

```bash
pytest tests/unit/test_utils/test_llm.py -v
```

Run only the live OpenAI connectivity check:

```bash
export RUN_OPENAI_LIVE_TESTS=true
pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call
```

On Windows PowerShell:

```powershell
$env:RUN_OPENAI_LIVE_TESTS="true"
pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call
```

Then validate the server behavior that consumes the LLM:

```bash
pytest tests/unit/test_rag_server/test_response_generator.py -v
pytest tests/unit/test_rag_server/test_rag_main_core_components.py -v
pytest tests/unit/test_rag_server/test_query_rewriting.py -v
pytest tests/unit/test_rag_server/test_query_decomposition.py -v
pytest tests/unit/test_rag_server/test_summary_endpoint.py -v
pytest tests/unit/test_utils/test_summarization.py -v
```

If you are changing only the LLM endpoint or model, these tests give the highest signal first.

## Live OpenAI connectivity test

The repository includes an opt-in live test that verifies:

- the OpenAI API key is valid
- the configured model is reachable
- the OpenAI-backed `get_llm(...)` path returns content

Requirements:

- `APP_LLM_APIKEY` or `OPENAI_API_KEY` must be set
- `RUN_OPENAI_LIVE_TESTS=true`

Command:

```bash
pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call
```

## End-to-end smoke test

For a real pipeline check, run the servers and then hit the RAG API.

Example compose flow:

```bash
docker compose -f deploy/compose/docker-compose-ingestor-server.yaml up -d
docker compose -f deploy/compose/docker-compose-rag-server.yaml up -d
```

## Run the RAG backend on localhost

To run only the RAG backend locally on `localhost:8081`:

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host 127.0.0.1 --port 8081
```

If you prefer the hostname `localhost` in the startup log:

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host localhost --port 8081
```

The backend will then be available at:

- `http://127.0.0.1:8081/v1/docs`
- `http://127.0.0.1:8081/health`
- `http://127.0.0.1:8081/v1/generate`

Notes:

- this starts only the RAG backend service
- `use_knowledge_base=false` is the best first test for OpenAI generation
- `use_knowledge_base=true` also requires the configured vector database and ingested documents

For local Python startup without Compose:

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host 127.0.0.1 --port 8081
```

If you also need the ingestor server:

```bash
python -m uvicorn nvidia_rag.ingestor_server.server:app --host 127.0.0.1 --port 8082
```

### Test OpenAI generation without retrieval

This is the first backend check to run when validating OpenAI.

```bash
curl -sS -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data-raw '{"messages":[{"role":"user","content":"Say hello in one sentence."}],"use_knowledge_base":false,"stream":false}'
```

Expected outcome:

- HTTP `200`
- JSON response with a non-empty assistant message
- no vector database dependency involved

### Test OpenAI generation with streaming

```bash
curl -N -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data-raw '{"messages":[{"role":"user","content":"Say hello in one sentence."}],"use_knowledge_base":false,"stream":true}'
```

### Test the OpenAI-compatible alias

```bash
curl -sS -X POST http://127.0.0.1:8081/chat/completions \
  -H "Content-Type: application/json" \
  --data-raw '{"messages":[{"role":"user","content":"Return one short sentence."}],"use_knowledge_base":false,"stream":false}'
```

### Test full application RAG pipeline

Only run this after the vector store is available and documents have been ingested.

```bash
curl -sS -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data-raw '{"messages":[{"role":"user","content":"What does this repository do?"}],"use_knowledge_base":true,"stream":false}'
```

If you get an error mentioning `Milvus`, `vector database`, or `localhost:19530`, then the OpenAI LLM may still be working, but the retrieval layer is not available yet.

## Integration test runner

The integration suite already includes RAG-generation and summary coverage.

Install integration requirements:

```bash
pip install -r tests/integration/requirements.txt
```

Run the highest-value LLM-facing sequences:

```bash
python -m tests.integration.main --sequence basic
python -m tests.integration.main --sequence custom_prompt
```

Useful targeted test cases live in:

- `tests/integration/test_cases/rag_generation.py`
- `tests/integration/test_cases/query_rewriting.py`
- `tests/integration/test_cases/reflection.py`
- `tests/integration/test_cases/summary.py`
- `tests/integration/test_cases/vlm_generation.py`

## How to switch the LLM for testing

The least disruptive switch is environment-only.

### Main generation model

```bash
export APP_LLM_MODELENGINE="openai"
export APP_LLM_MODELNAME="gpt-4o-mini"
export APP_LLM_SERVERURL="https://api.openai.com/v1"
export APP_LLM_APIKEY="your-api-key"
```

### Query rewriter model

```bash
export APP_QUERYREWRITER_MODELNAME="your-model-name"
export APP_QUERYREWRITER_SERVERURL="http://your-llm-endpoint/v1"
export APP_QUERYREWRITER_APIKEY="your-api-key"
```

### Filter generator model

```bash
export APP_FILTEREXPRESSIONGENERATOR_MODELNAME="your-model-name"
export APP_FILTEREXPRESSIONGENERATOR_SERVERURL="http://your-llm-endpoint/v1"
export APP_FILTEREXPRESSIONGENERATOR_APIKEY="your-api-key"
```

### Summarization model

```bash
export SUMMARY_LLM="your-model-name"
export SUMMARY_LLM_SERVERURL="http://your-llm-endpoint/v1"
export SUMMARY_LLM_APIKEY="your-api-key"
```

### Reflection model

```bash
export REFLECTION_LLM="your-model-name"
export REFLECTION_LLM_SERVERURL="http://your-llm-endpoint/v1"
export REFLECTION_LLM_APIKEY="your-api-key"
```

### VLM model

```bash
export APP_VLM_MODELNAME="your-vlm-model-name"
export APP_VLM_SERVERURL="http://your-vlm-endpoint/v1"
export APP_VLM_APIKEY="your-api-key"
```

## Recommended test order when trying OpenAI

1. Run `tests/unit/test_utils/test_configuration.py`.
2. Run `tests/unit/test_utils/test_llm.py`.
3. Run `pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call`.
4. Start the RAG server on `127.0.0.1:8081`.
5. Call `/v1/generate` with `use_knowledge_base=false`.
6. Only after that, bring up Milvus and run `/v1/generate` with `use_knowledge_base=true`.
7. Run `python -m tests.integration.main --sequence basic`.

This order isolates provider and prompt-format issues before you debug retrieval or ingestion noise.

## What to watch for when using OpenAI

- reasoning-token options in `get_llm(...)` are NVIDIA-model specific
- guardrails mode currently uses an OpenAI-style client against the guardrails endpoint
- `src/nvidia_rag/rag_server/vlm.py` already assumes an OpenAI-compatible API surface
- embeddings were not switched to OpenAI in this change
- `use_knowledge_base=true` will still fail if the vector database is unavailable
- a successful live OpenAI unit test does not guarantee full RAG success without retrieval infrastructure

## Best seams for experimentation

If the goal is learning rather than production migration, start in this order:

1. `APP_LLM_*`: main answer generation
2. `APP_QUERYREWRITER_*`: query rewriting quality and latency
3. `SUMMARY_*`: long-context behavior
4. `src/nvidia_rag/rag_server/vlm.py`: multimodal compatibility

Leave embeddings and reranking unchanged at first. That keeps retrieval quality stable while you evaluate only the LLM swap.

## Suggested next repo changes

If you want to make provider swapping easier after initial testing, the next refactors should be:

1. add explicit provider enums in `LLMConfig.model_engine`
2. split `get_llm(...)` into provider-specific builders
3. add param-normalization tests for OpenAI-compatible versus NVIDIA-specific kwargs
4. add a dedicated smoke test matrix for generation, rewriting, reflection, and summarization

## Related learning guide

For a beginner-oriented walkthrough with exercises and layer-by-layer debugging, see:

- `docs/learning-llm-integration.md`

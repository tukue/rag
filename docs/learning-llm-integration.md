<!--
  SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
  SPDX-License-Identifier: Apache-2.0
-->

# Learning Path: LLM Integration (OpenAI and Open-Source Models)

This guide is a practical, step-by-step learning path for integrating and testing LLMs in this repository.

It is designed for learners who want to:

- understand where LLM integration happens in the code
- switch between OpenAI and open-source models
- validate the pipeline incrementally
- debug failures by dependency layer (LLM vs retrieval vs ingestion)

## Learning outcomes

By the end of this guide, you should be able to:

1. configure this repo to use OpenAI for generation
2. run local checks to validate OpenAI key/model connectivity
3. run the RAG backend on localhost and test generation
4. understand why `use_knowledge_base=true` depends on vector database services
5. swap to an open-source model exposed through an OpenAI-compatible API

## Architecture map for learners

Main files to focus on:

- `src/nvidia_rag/utils/llm.py`: LLM factory (`get_llm`)
- `src/nvidia_rag/utils/configuration.py`: env-driven config and `.env` autoload
- `src/nvidia_rag/rag_server/server.py`: `/v1/generate` API endpoint
- `src/nvidia_rag/rag_server/main.py`: control flow (`use_knowledge_base` path split)
- `tests/unit/test_utils/test_llm.py`: LLM unit and live connectivity tests

How requests flow:

- `use_knowledge_base=false`: direct LLM generation path
- `use_knowledge_base=true`: retrieval + reranking + LLM path (requires vector DB and data)

## Step 0: Environment setup

From repo root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .[all]
python -m pip install -r tests/unit/requirements-test.txt
```

Windows PowerShell activation:

```powershell
.venv\Scripts\activate
```

## Step 1: Configure OpenAI in `.env`

Create or update repo-root `.env`:

```bash
APP_LLM_MODELENGINE=openai
APP_LLM_MODELNAME=gpt-4o-mini
APP_LLM_SERVERURL=https://api.openai.com/v1
APP_LLM_APIKEY=your-openai-api-key
```

Notes:

- `.env` is ignored by git in this branch, so secrets stay local.
- `.env` autoload is enabled by default.
- To disable autoload, set `APP_AUTOLOAD_DOTENV=false`.

## Step 2: Verify config loading quickly

```bash
python - <<'PY'
import os
print("APP_LLM_MODELENGINE:", os.getenv("APP_LLM_MODELENGINE"))
print("APP_LLM_MODELNAME:", os.getenv("APP_LLM_MODELNAME"))
print("APP_LLM_SERVERURL:", os.getenv("APP_LLM_SERVERURL"))
print("APP_LLM_APIKEY loaded:", bool(os.getenv("APP_LLM_APIKEY")))
PY
```

If `APP_LLM_APIKEY loaded` is `False`, fix `.env` before continuing.

## Step 3: Run unit tests for LLM integration

```bash
pytest tests/unit/test_utils/test_llm.py -v
pytest tests/unit/test_utils/test_configuration.py -v
```

These validate:

- OpenAI branch wiring in `get_llm(...)`
- configuration loading behavior
- parser/stream behavior in LLM utilities

## Step 4: Run the live OpenAI connectivity test

This calls the real OpenAI endpoint with your key.

Linux/macOS/bash:

```bash
export RUN_OPENAI_LIVE_TESTS=true
pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call
```

Windows PowerShell:

```powershell
$env:RUN_OPENAI_LIVE_TESTS="true"
pytest tests/unit/test_utils/test_llm.py -v -k openai_live_call
```

Expected: `1 passed` for the live test.

## Step 5: Run the backend on localhost

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host 127.0.0.1 --port 8081
```

Open docs:

- `http://127.0.0.1:8081/v1/docs`
- `http://127.0.0.1:8081/health`

## Step 6: Validate direct LLM generation first

Use `use_knowledge_base=false` to isolate LLM integration from retrieval dependencies.

```bash
cat > request.json <<'EOF'
{
  "messages": [
    {
      "role": "user",
      "content": "Say hello in one sentence."
    }
  ],
  "use_knowledge_base": false
}
EOF

curl -sS -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data @request.json
```

Important:

- `/v1/generate` returns a streaming response format.
- Opening `/v1/generate` in a browser sends `GET`, which returns `405 Method Not Allowed`.

## Step 7: Validate full RAG pipeline

When you set `use_knowledge_base=true`, you must have:

- vector DB reachable (for example Milvus)
- collection created
- documents ingested

Then run:

```bash
cat > request-rag.json <<'EOF'
{
  "messages": [
    {
      "role": "user",
      "content": "What does this repository do?"
    }
  ],
  "use_knowledge_base": true
}
EOF

curl -sS -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data @request-rag.json
```

If you see Milvus/vector DB errors, LLM integration may still be correct; retrieval infra is the failing layer.

## Step 8: Try an open-source LLM (OpenAI-compatible endpoint)

This repo can use open-source models if they are exposed via an OpenAI-compatible API.

### Example: local OpenAI-compatible server

Set `.env` to your local endpoint/model:

```bash
APP_LLM_MODELENGINE=openai
APP_LLM_MODELNAME=your-local-model-name
APP_LLM_SERVERURL=http://localhost:8000/v1
APP_LLM_APIKEY=dummy-or-local-key
```

Then repeat Steps 3, 4 (if endpoint requires auth), 5, and 6.

### Example endpoint providers

- self-hosted vLLM with OpenAI-compatible API
- Ollama (when configured with OpenAI-compatible endpoint behavior)
- any gateway exposing OpenAI-compatible `/v1/chat/completions`

## Debugging by layer

Use this order to debug quickly:

1. **Config layer**: verify env values are loaded
2. **LLM SDK layer**: run live OpenAI connectivity test
3. **Backend direct generation**: call `/v1/generate` with `use_knowledge_base=false`
4. **Retrieval layer**: only then test `use_knowledge_base=true`
5. **Ingestion/data layer**: validate collections/documents for RAG queries

## Common errors and fixes

`405 Method Not Allowed` on `/v1/generate`:

- You used `GET`. Use `POST`.

`503 Service Unavailable` mentioning Milvus/vector DB:

- Retrieval dependencies are unavailable.
- Test with `use_knowledge_base=false` first.

`ModuleNotFoundError: nvidia_rag` during tests:

- Install package in editable mode: `pip install -e .[all]`.

Live OpenAI test skipped:

- Set `RUN_OPENAI_LIVE_TESTS=true`.
- Ensure `APP_LLM_APIKEY` or `OPENAI_API_KEY` is set.

## Suggested hands-on learning sequence

1. Run unit tests for `test_llm.py` and `test_configuration.py`.
2. Pass the live OpenAI connectivity test.
3. Run backend and pass direct generation with `use_knowledge_base=false`.
4. Bring up vector DB and ingestion stack.
5. Pass full RAG query with `use_knowledge_base=true`.
6. Switch to an open-source OpenAI-compatible endpoint and repeat.

## Related docs

- [Run and Test the LLM Pipeline](llm-pipeline-testing.md)
- [Change the LLM or Embedding Model](change-model.md)
- [Use the RAG Python Package](python-client.md)
- [Troubleshooting](troubleshooting.md)

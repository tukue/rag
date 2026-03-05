<!--
  SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
  SPDX-License-Identifier: Apache-2.0
-->

# Run the RAG Backend on localhost

This guide shows how to run the RAG backend server locally at `localhost:8081`.

## Prerequisites

- You are in the repo root.
- A Python virtual environment is activated.
- Dependencies are installed.

```bash
python -m pip install -e .[all]
python -m pip install -r tests/unit/requirements-test.txt
```

## Start the backend server

Use one of these commands:

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host 127.0.0.1 --port 8081
```

or

```bash
python -m uvicorn nvidia_rag.rag_server.server:app --host localhost --port 8081
```

## Verify the server is up

Open:

- `http://127.0.0.1:8081/v1/docs`
- `http://127.0.0.1:8081/health`

## Test generation endpoint

`/v1/generate` is a `POST` endpoint. A browser `GET` request will return `405 Method Not Allowed`.

Create a request file:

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
```

Call the endpoint:

```bash
curl -sS -X POST http://127.0.0.1:8081/v1/generate \
  -H "Content-Type: application/json" \
  --data @request.json
```

## Common issues

`{"detail":"Not Found"}`:

- You hit `/` instead of a valid route. Use `/v1/docs`, `/health`, or `/v1/generate`.

`{"detail":"Method Not Allowed"}`:

- You used `GET` on `/v1/generate`. Use `POST`.

`503 Service Unavailable` mentioning Milvus or vector DB:

- Retrieval dependencies are unavailable.
- For initial LLM checks, keep `use_knowledge_base=false`.

## Related docs

- [Learning Path: LLM Integration](learning-llm-integration.md)
- [Run and Test the LLM Pipeline](llm-pipeline-testing.md)

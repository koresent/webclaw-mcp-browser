# webclaw-mcp-browser

Custom container image for [webclaw](https://github.com/0xMassi/webclaw) `webclaw-mcp` built with `--features browser` and bundled with Chromium for full JavaScript / SPA rendering over Streamable HTTP MCP.

## Usage

```bash
docker run --rm -p 8000:8000 --shm-size=1g \
  -e WEBCLAW_MCP_TOKEN=your-secret-token \
  ghcr.io/koresent/webclaw-mcp-browser:latest
```

The MCP endpoint is exposed at `http://localhost:8000/mcp` with `Authorization: Bearer <WEBCLAW_MCP_TOKEN>`.

## Optional LLM Environment Variables

For `extract`, `summarize`, and `research` tools:

- `OPENAI_API_KEY`: API key for OpenAI or an OpenAI-compatible gateway
- `OPENAI_BASE_URL`: Custom base URL (e.g., `http://omniroute.omniroute.svc.cluster.local/v1`)
- `OPENAI_MODEL`: Model name

The image is rebuilt weekly via GitHub Actions to track upstream `0xMassi/webclaw`.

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

- **Anthropic-compatible (recommended for custom model/combo routing, e.g., OmniRoute):**
  - `ANTHROPIC_API_KEY`: API key for Anthropic or an Anthropic-compatible gateway
  - `ANTHROPIC_BASE_URL`: Custom base URL (e.g., `http://omniroute.omniroute.svc.cluster.local/v1`)
  - `ANTHROPIC_MODEL`: Model or combo name (e.g., `auto-free`)
- **Gemini-compatible:** `GEMINI_API_KEY`, `GEMINI_BASE_URL`, `GEMINI_MODEL`
- **OpenAI-compatible:** `OPENAI_API_KEY`, `OPENAI_BASE_URL` (upstream `0xMassi/webclaw` does not read `OPENAI_MODEL` and hardcodes `gpt-4o-mini`).

The container sets `WEBCLAW_CHROME=/usr/local/bin/chromium-wrapper` to run Chromium with `--no-sandbox --disable-dev-shm-usage` where unprivileged user namespaces are unavailable.

The image is rebuilt weekly via GitHub Actions to track upstream `0xMassi/webclaw`.

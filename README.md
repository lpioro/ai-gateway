# AI Gateway LAN

Public open-source self-hosted AI chat gateway. UI and conversation database remain on your host; using cloud providers sends prompts to those providers.

## PI-LAB Workspace

The current `main` branch includes a responsive chat-first workspace, four themes, project-memory review, a provider-status page, basic SQLite observability counters and **workspace profiles**. Profile and connection controls live in the left sidebar. See the [workspace guide](deploy/WORKSPACE.md) and [profiles guide](deploy/PROFILES.md).

Profiles are personalized workspaces, **not independent authenticated accounts**. A shared gateway password protects the application; profile switching does not isolate sensitive information between different people. Provider configuration wizard and vector/semantic RAG are not yet implemented. Text, Markdown, CSV, JSON, text-based PDF and DOCX ingestion is available in the Knowledge Base.

## Features

- Responsive ChatGPT-inspired web UI, model selector, streaming responses
- Project Knowledge Base: paste content or upload TXT/MD/CSV/JSON/PDF/DOCX (5 MB max), preview, approve, search and delete local sources
- Local safe Markdown formatting in assistant answers: headings, paragraphs, emphasis, lists, links, blockquotes and fenced code blocks (also when reopening chat history)
- SQLite chat history and chat deletion API
- Named workspace profiles with per-profile chat lists, preferred provider, visual theme and optional answer instructions
- Expandable password/connection section in the left sidebar
- Ollama (local), OpenAI, Groq and Gemini via OpenAI-compatible Chat Completions endpoints
- Server-enforced `FORCE_LOCAL_ONLY=true` mode
- Docker Compose, Proxmox LXC deployment example
- GitHub Actions: pytest + GHCR image build

**Security warning:** This is an MVP prototype. The UI sends a shared password in a request header. Do not expose directly to the Internet or untrusted LAN. Use a strong password, TLS behind a proxy, firewall rules and stronger session authentication before multi-user deployment.

## Install natively in Proxmox LXC (no Docker)

Use the native installer on Debian/Ubuntu inside your existing LXC:

```bash
apt-get update && apt-get install -y git
git clone https://github.com/lpioro/ai-gateway.git /root/ai-gateway-src
cd /root/ai-gateway-src
bash scripts/install-lxc.sh
```

It configures a Python virtual environment, a dedicated system user, SQLite persistence in `/var/lib/ai-gateway`, settings in `/etc/ai-gateway/gateway.env` and a systemd service. Default bind is loopback only. GitHub Actions also provides a downloadable native `tar.gz` package. See [full LXC instructions](deploy/LXC.md).

## Run locally with Docker

```bash
cp .env.example .env
# Edit .env: change GATEWAY_PASSWORD
docker compose up -d --build
```

Open http://127.0.0.1:8080 (loopback only by default). To expose on your LAN intentionally, set `LAN_BIND_IP` to the LAN IP of your Docker host, and restrict access at firewall level.

For local Ollama, configure a reachable `OLLAMA_BASE_URL` from inside the container. Example: `http://host.docker.internal:11434`, provided Ollama listens on the matching host interface.

## GHCR / Proxmox LXC

Image: `ghcr.io/lpioro/ai-gateway:latest` (available after a successful GitHub Actions build and package publication).

```bash
cp .env.example .env
docker compose -f deploy/compose.ghcr.yaml pull
docker compose -f deploy/compose.ghcr.yaml up -d
```

GHCR package visibility must be changed to public separately if anonymous pulls are desired. Docker inside LXC needs appropriate nesting configuration and host security review; a Proxmox VM is the more isolated option.

## Local Context Engine

Project-scoped, approval-gated local memory using SQLite FTS5: select a project, propose facts, approve/reject them, and preview exactly which relevant approved notes may be sent to the chosen model. No pending facts are sent. See [context engine documentation](deploy/CONTEXT.md). Cloud providers receive the selected context with your question; use Local Only for private inference.

## Knowledge Base

In **Baza wiedzy**, select a project, paste text or upload a document, inspect the extracted content, and explicitly approve the source before it can appear in model context. Original files are not retained; extracted text is chunked and stored in SQLite FTS5. Only approved sources enter the prompt when project context is enabled. The **Retrieval Inspector** shows FTS5 scores, selected/excluded fragments and context character budget without calling an AI provider. See [Knowledge Base guide](deploy/KNOWLEDGE.md).

## API

- `GET /healthz` — basic health check
- `GET /api/models` — configured models
- `GET /api/knowledge?project_id=...` — project knowledge sources
- `POST /api/knowledge/paste` — paste a document
- `POST /api/knowledge/upload` — multipart file import
- `POST /api/knowledge/search` — local keyword retrieval
- `GET/PATCH/DELETE /api/knowledge/{id}?project_id=...` — preview, review and delete
- `GET /api/chats` — history list (optional `?profile_id=...` filter)
- `GET /api/profiles` — list profiles
- `POST /api/profiles` — create named workspace profile
- `PUT /api/profiles/{id}` — update profile name, instructions, preferred provider, theme
- `GET /api/observability/summary` — local aggregate counters
- `GET /api/chats/{id}` — messages
- `DELETE /api/chats/{id}` — delete chat
- `POST /api/chat` — SSE stream (optional `profile_id`, default `default`)

Protected routes require an `X-Gateway-Password` header.

## Tests

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

No API keys or real personal data belong in the repository. MIT licensed.

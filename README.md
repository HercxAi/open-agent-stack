# Open Agent Stack

Build your own team of personal AI agents from open-weight models and open-source tools. Everything runs on a laptop: local inference, a tool-calling runtime, specialist subagents, durable memory, routines, skills, and approval gates.

This is a reference implementation of a **personal agent platform** you can read, run, and reshape. Swap Llama 3.x, Qwen 2.5, Mistral, or any other model that speaks a chat-completions HTTP API through Ollama, vLLM, or llama.cpp.

Maintained by [Jeffery Olfert](https://github.com/HercxAi).

## What you get

- **Model layer.** One client for Ollama, vLLM, and llama.cpp. Change `llm.model` in config to swap models.
- **Agent runtime.** A tool-calling loop, a primary coordinator, and specialist subagents with their own personas and tool lists.
- **Tools.** Workspace-jailed files, sandboxed shell, PowerShell (`pwsh`), SearXNG search, HTTP fetch with SSRF guards, optional Playwright, and an MCP stdio client.
- **Memory.** Typed facts and preferences in SQLite, plus vector recall. Uses a local embedding model when one is available, and a hashing fallback otherwise.
- **Routines.** Cron schedules and named events that fire saved prompts.
- **Skills.** Markdown files the agent loads on demand.
- **Safety.** Approval gates for risky actions, and tool output wrapped as untrusted data.
- **Interfaces.** A CLI, an HTTP API, and a small web chat UI.
- **Local stack.** Docker Compose for Ollama, SearXNG, and the app.
- **.NET client.** A C# SDK and console sample that talk to the HTTP API.

## Architecture

```mermaid
flowchart TB
    subgraph interfaces [Interfaces]
        CLI[CLI]
        Web[Web chat]
        API[HTTP API]
        DotNet[".NET client"]
    end

    subgraph runtime [Agent runtime]
        Primary[Primary coordinator]
        Loop[Tool-calling loop]
        Spec[Specialist subagents]
        Skills[Markdown skills]
        Routines[Cron and event routines]
    end

    subgraph safety [Safety]
        Gate[Approval gates]
        Untrusted[Untrusted tool output]
        Jail[Workspace jail]
    end

    subgraph tools [Tools]
        Files[File read / write]
        Shell[Sandboxed shell]
        PowerShell[PowerShell pwsh]
        Search[SearXNG search]
        Fetch[Web fetch]
        Browser[Playwright]
        MCP[MCP client]
        MemoryTools[Memory tools]
    end

    subgraph memory [Memory]
        SQLite[(SQLite facts and preferences)]
        Vectors[Vector recall]
        Embed[Open embedding model or hash fallback]
    end

    subgraph models [Open-weight models]
        Ollama[Ollama]
        VLLM[vLLM]
        LlamaCpp[llama.cpp]
    end

    CLI --> Primary
    Web --> API
    DotNet --> API
    API --> Primary
    Primary --> Loop
    Loop --> Spec
    Loop --> Skills
    Routines --> Primary
    Loop --> Gate
    Gate --> tools
    tools --> Untrusted
    Untrusted --> Loop
    Files --> Jail
    MemoryTools --> SQLite
    SQLite --> Vectors
    Embed --> Vectors
    Loop --> Ollama
    Loop --> VLLM
    Loop --> LlamaCpp
```

A turn looks like this:

1. The coordinator loads its persona, skill catalog, and recalled memory.
2. The model either answers or requests tools.
3. Risky tools wait for approval. Every tool result is wrapped as untrusted data.
4. The coordinator may `delegate` to a specialist with a narrower tool list.
5. The loop continues until the model returns a final answer or hits the step limit.

## Quickstart

You need Python 3.11+ and a local model server. [Ollama](https://ollama.com) is the shortest path.

```bash
# 1. Serve an open-weight model that can call tools
ollama pull llama3.2
ollama pull nomic-embed-text
ollama serve

# 2. Install the stack
git clone https://github.com/HercxAi/open-agent-stack.git
cd open-agent-stack
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 3. Check the model server, then chat
oas doctor
oas chat
```

Try:

```
Remember that I prefer short answers.
What do you remember about how I like replies?
```

Other models work the same way:

```bash
ollama pull qwen2.5
OAS_LLM_MODEL=qwen2.5 oas chat --once "List the files in this repo."
```

Point at vLLM or llama.cpp by changing `llm.base_url` in `config/default.yaml` or `OAS_LLM_BASE_URL`. Both expose a compatible `/v1/chat/completions` route.

### Web chat

```bash
oas serve
```

Open [http://127.0.0.1:8787](http://127.0.0.1:8787). The same process serves the API:

```bash
curl -s http://127.0.0.1:8787/health
curl -s http://127.0.0.1:8787/chat \
  -H 'content-type: application/json' \
  -d '{"message":"List available skills","agent":"coordinator"}'
```

### Full local stack

```bash
docker compose up --build
docker compose exec ollama ollama pull llama3.2
```

Compose starts Ollama on `11434`, SearXNG on `8080`, and the app on `8787`.

## Agent automation with PowerShell on Omarchy

Omarchy is an Arch Linux + Hyprland desktop. This stack can drive it with a
first-class PowerShell tool: `pwsh -NoProfile -NonInteractive`, structured JSON
via `ConvertTo-Json`, timeouts, a working directory, and the same approval gate
as `shell`.

### Quickstart

```bash
git clone https://github.com/HercxAi/open-agent-stack.git
cd open-agent-stack
bash integrations/omarchy/install.sh

ollama pull llama3.2
ollama pull nomic-embed-text

export OAS_CONFIG="$PWD/integrations/omarchy/config.yaml"
oas doctor
oas chat --agent omarchy-automator --agents-dir integrations/omarchy/agents
```

Try:

```
Run the health report and summarize disk, memory, and failed services.
Dry-run a cache cleanup.
Back up my Hyprland config and dotfiles.
```

The Omarchy config lets PowerShell use your home directory so backups can read
`~/.config/hypr`. File tools stay inside the workspace. Cache cleanup is a dry
run until you approve `-Apply`.

Preview the installer:

```bash
bash integrations/omarchy/install.sh --dry-run --skip-packages
```

Walker picks up `Open Agent Stack` after install. An optional Hyprland binding
is in `integrations/omarchy/hypr/bindings.conf` (`SUPER ALT, O` opens the local
web chat). Details: [integrations/omarchy](integrations/omarchy/README.md).

### Optional browser tool

```bash
pip install -e ".[browser]"
playwright install chromium
```

## How to build your own agent

An agent is a YAML persona plus a tool list. The runtime does the rest.

1. **Add a profile** under `config/agents/`:

```yaml
name: editor
role: specialist
description: Tightens drafts without changing meaning.
tools:
  - file_read
  - file_write
  - skill_load
persona: |
  You edit for clarity. Keep the author's voice. Return the revised text.
```

2. **Give it a skill** in `skills/edit.md` with YAML frontmatter (`name`, `description`) and a short procedure in the body. The agent sees the catalog on every turn and loads a skill when it needs the details.

3. **Register it with the coordinator** by adding `editor` as a specialist. Profiles with `role: specialist` become delegate targets. Keep `delegate` on the primary agent only.

4. **Choose tools on purpose.** A researcher does not need `file_delete`. A writer does not need `shell`. Narrow lists make local models more reliable.

5. **Store durable context** with `memory_write` (`fact`, `preference`, or `note`). Recall is automatic at the start of a turn and available through `memory_search`.

6. **Gate side effects.** `shell`, `file_delete`, `send_message`, and `mcp_call` are risky by default. Set `safety.approval_mode` to `prompt` (CLI), `queue` (API), `auto` (tests), or `deny`.

7. **Swap the model** without touching agent code:

```yaml
llm:
  base_url: http://127.0.0.1:11434/v1
  model: qwen2.5
```

Run the new specialist through the coordinator, or talk to it directly:

```bash
oas chat --agent editor
```

## Example: job-search team

`config/agents/job-search/` is a complete multi-agent setup:

| Agent | Responsibility |
| --- | --- |
| `job-coordinator` | Stores constraints, delegates, asks before any send |
| `listings` | Searches and screens openings |
| `resume` | Maps a listing to resume evidence |
| `outreach` | Drafts recruiter notes |

```bash
oas chat --agent job-coordinator --agents-dir config/agents/job-search
```

```
Remember that I want remote C# / .NET architect roles, US hours, no relocation.
Find three matching listings and draft a short note for the best one.
```

The coordinator should write the preference, ask `listings` to search, ask `resume` to assess fit, and ask `outreach` for a draft. Sending stays behind an approval gate. See [examples/job-search](examples/job-search/README.md).

## Safety model

- **Approvals.** Risky tools do not run until the configured gate allows them.
- **Untrusted output.** Tool results are wrapped in `<untrusted>` tags. The system prompt tells the model to treat that text as data.
- **Workspace jail.** File tools cannot escape the configured workspace.
- **SSRF guard.** `web_fetch` refuses private, loopback, and link-local addresses unless you opt in.
- **Shell limits.** Commands run in the workspace with a timeout. A small denylist blocks obviously destructive patterns.
- **Outbox, not delivery.** `send_message` queues a local record. Nothing leaves the machine until you add a connector.

This is a laptop reference stack, not a hardened multi-tenant service. Keep it on localhost.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `OAS_LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Model server |
| `OAS_LLM_MODEL` | `llama3.2` | Chat model name |
| `OAS_EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model |
| `OAS_EMBEDDING_BACKEND` | `auto` | `auto`, `hash`, or `remote` |
| `OAS_SEARXNG_URL` | `http://127.0.0.1:8080` | Search backend |
| `OAS_APPROVAL_MODE` | `prompt` | `prompt`, `auto`, `deny`, `queue` |
| `OAS_DATA_DIR` | `data` | SQLite and runtime files |

MCP servers are listed in `config/default.yaml`:

```yaml
mcp_servers:
  - name: echo
    command: python
    args: ["tests/fixtures/mcp_echo_server.py"]
```

The runtime speaks MCP over stdio: initialize, `tools/list`, `tools/call`.

## .NET client

C# apps can call a running stack without reimplementing the runtime:

```bash
oas serve
dotnet run --project sdk/dotnet/samples/ConsoleChat -- http://127.0.0.1:8787
```

See [sdk/dotnet/README.md](sdk/dotnet/README.md).

## Project layout

```
config/                 Model, safety, agent, and routine YAML
skills/                 Markdown skills loaded on demand
src/open_agent_stack/   Runtime, tools, memory, CLI, API
examples/job-search/    Multi-agent walkthrough
integrations/omarchy/   PowerShell automation for Omarchy
sdk/dotnet/             C# HTTP client and sample
tests/                  Mock-model unit and integration tests
docker-compose.yml      Ollama + SearXNG + app
```

## Tests

Tests mock the model. They do not need Ollama.

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -q
dotnet test sdk/dotnet/OpenAgentStack.sln
```

GitHub Actions runs the Python lint/test job and the .NET build on every push and pull request.

## Roadmap

- Streaming tokens in the CLI and web chat
- Stronger shell sandbox (bubblewrap or a container per command)
- First-party MCP servers for calendar and mail, still behind approval gates
- Hybrid recall that mixes keyword filters with embeddings
- Multi-user workspaces with separate memory stores
- Eval harness for tool-calling quality across Llama, Qwen, and Mistral

## License

MIT. See [LICENSE](LICENSE).

# LangChain Deep Agents

An interface for interacting with AI agents. These agents are equipped with an advanced harness that enables them to make sound decisions when using their tools, allowing them to operate flexibly in response to a wide variety of requests.

All commands below are run from the repository root, with the virtual environment active. Every interface accepts `--agent NAME` to choose the agent (default: `laura`).

### CLI

```bash
python -m deep_agents.frontend.cli
```

Set `DEEP_AGENTS_DEBUG=1` to show full tracebacks on errors.

### Web page

```bash
python -m deep_agents.frontend.web.server --port 5000
```

A chat interface laid out like claude.ai: pinned and recent conversations, search (`Ctrl+K`), new chat (`Ctrl+Shift+O`), light and dark themes, live subagent steps, stop, retry and edit of the last message. The interface texts are in Italian. Default port: `8000`.

### Tracing Dashboard

```bash
python -m deep_agents.frontend.tracing --port 5001
```

Read-only view of the runs recorded in `deep_agents/data/tracing/`. Default port: `8100`. Other options: `--no-browser`, `--data-dir FOLDER`, `--build OUTPUT.html`, `--check`, `--smoke`.

### Streaming events

```bash
python -m deep_agents.frontend.events "your question" --level secondary --jsonl events.jsonl
```

Prints the agent's streaming events one per line. `--level` is `primary`, `secondary` or `debug`.

### Parser application

```bash
python -m deep_agents.applications.parser "text to analyze" --model provider:model
```

Analyzes a text and returns JSON. Without a text, it uses a built-in example.

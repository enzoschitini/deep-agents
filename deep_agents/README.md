# LangChain Deep Agents

An interface for interacting with AI agents. These agents are equipped with an advanced harness that enables them to make sound decisions when using their tools, allowing them to operate flexibly in response to a wide variety of requests.

### CLI

```bash
python -m deep_agents.cli
```

### Web page

```bash
python -m deep_agents.server --port 5000
```

A chat interface laid out like claude.ai: pinned and recent conversations, search (`Ctrl+K`), new chat (`Ctrl+Shift+O`), light and dark themes, live subagent steps, stop, retry and edit of the last message. The interface texts are in Italian.

### Tracing Dashboard

```bash
python -m deep_agents.tracing_app --port 5001
```
# LangChain Deep Agents

Collection of projects dedicated to AI agent development and research. The main piece is an interface for interacting with AI agents equipped with an advanced harness, which lets them make sound decisions when using their tools and operate flexibly in response to a wide variety of requests.

## **Getting Started Guide**

### **1. Update the Project**

First, make sure you're on the correct branch and that your code is up to date:

```
git checkout production
git pull
git checkout -b your-branch-name
```

---

### **2. Create the Virtual Environment**

> **Requirement:** Python 3.14 or higher (version pinned in `.python-version`).
>

Create a virtual environment to isolate the project's dependencies:

```
python -m venv .venv
```

---

### **3. Activate the Virtual Environment**

#### **PowerShell**

```
.\.venv\Scripts\Activate.ps1
```

#### **CMD**

```
.venv\Scripts\activate.bat
```

After activation, your terminal should look like this:

```
(.venv) PS C:\Users\username\deep-agents>
```

> In VS Code, [.vscode/settings.json](.vscode/settings.json) already opens every new terminal with the `.venv` activated and uses it as the Python interpreter.

---

### **4. Install Dependencies**

#### **Using uv (recommended)**

```
uv sync
```

`uv sync` creates the `.venv` if it does not exist and installs exactly what is in `uv.lock`, so steps 2 and 3 are only needed when you are not using uv.

---

### **5. Set Up Environment Variables**

Copy the example file and fill in your own values:

```
copy .env.example .env
```

`.env` is ignored by git; `.env.example` is the versioned template (sensitive variables come empty). Only `ANTHROPIC_API_KEY` is needed for the default agent; the others are needed only by the features listed in the table.

| **Variable** | **Sensitive** | **Description** |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | yes | API key for Anthropic (Claude) models. Required by the default model in every prototype (`anthropic:claude-sonnet-4-6`); get one at console.anthropic.com. |
| `OPENAI_API_KEY` | yes | API key for OpenAI models. Also used to generate the embeddings of the Pinecone vector store (the client refuses to start without it). |
| `OPENAI_EMBEDDING_MODEL` | no | OpenAI embedding model used by the vector store. Default: `text-embedding-3-large`. |
| `GEMINI_API_KEY` | yes | API key for Google Gemini models. Only needed when an agent is configured with a Gemini model. |
| `GROQ_API_KEY` | yes | API key for Groq models. Only needed when an agent is configured with a Groq model. |
| `TAVILY_API_KEY` | yes | API key for Tavily, the web search tool. The Tavily tool fails on first use without it. |
| `PINECONE_API_KEY` | yes | API key for Pinecone, the vector database. Required by the vector store client together with `OPENAI_API_KEY`. |
| `PINECONE_ENVIRONMENT` | no | Pinecone region/environment of the index (e.g. `us-east-1`). |
| `PINECONE_INDEX_NAME` | no | Name of the Pinecone index. Default: `backai-vectorstore`. |
| `PINECONE_NAMESPACE` | no | Main Pinecone namespace used for searches and writes. |
| `PINECONE_GLOBAL_NAMESPACE` | no | Pinecone namespace shared by every agent. Default: `global`. |
| `ENV` | no | Name of the running environment (`development`, `production`...). |
| `DEEP_AGENTS_TRACING` | no | Turns run tracing on or off. Default: on; `0`, `false`, `off` or `no` disables it. |
| `DEEP_AGENTS_DEBUG` | no | When set (e.g. `1`), the CLI shows full tracebacks on errors. |
| `PARSER_LOG_LEVEL` | no | Log level of the parser application (`DEBUG`, `INFO`, `WARNING`...). Default: `WARNING`. The `--log-level` flag overrides it. |

Variables used only by the scripts in `src/docs/` and `study/prototypes/`, never by the main application: `MODELO` (model as `provider:model`), `OPENAI_MODEL`, `LANGGRAPH_URL`, `SHOW_CODE`, `MOSTRAR_PROMPT`, `PROMPT_MAX`. They all have defaults.

---

## **Running the Agents**

All commands are run from the repository root, with the virtual environment active (no `uv run` needed). Every interface accepts `--agent NAME` to choose the agent (default: `laura`).

### **CLI**

```
python -m src.frontend.cli
```

Interactive chat in the terminal. Set `DEEP_AGENTS_DEBUG=1` to show full tracebacks on errors.

### **Web application**

```
python -m src.frontend.web.server --port 5000
```

A chat interface laid out like claude.ai: pinned and recent conversations, search (`Ctrl+K`), new chat (`Ctrl+Shift+O`), light and dark themes, live subagent steps, stop, retry and edit of the last message. The interface texts are in Italian. Default port: `8000`; default host: `127.0.0.1` (this computer only, change with `--host`).

### **Tracing dashboard**

```
python -m src.frontend.tracing --port 5001
```

Read-only view of the runs recorded in `src/data/tracing/` (the local "LangSmith"). Default port: `8100`. Other options: `--no-browser`, `--data-dir FOLDER`, `--build OUTPUT.html`, `--check`, `--smoke`. Tracing is recorded by the agents while they run; set `DEEP_AGENTS_TRACING=0` to stop recording.

### **Streaming events**

```
python -m src.frontend.events "your question" --level secondary --jsonl events.jsonl
```

Prints the agent's streaming events one per line. `--level` is `primary`, `secondary` or `debug`.

### **Parser application**

```
python -m src.applications.parser "text to analyze" --model provider:model
```

Analyzes a text and returns JSON. Without a text, it uses a built-in example.

---

## **Tests**

```
python -m pytest
```

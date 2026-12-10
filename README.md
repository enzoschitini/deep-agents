<div align="center">

<img src="image/logo_blink.svg" alt="Alighiero logo" width="218">

# Alighiero · AI Ecosystem

<i>trasumanar: going beyond the human</i>

**Agents that plan, delegate and use tools, with a harness built to make sound decisions.**

Chat in the terminal or in the browser, and inspect every run in a local tracing dashboard.

<br>

[![Python](https://img.shields.io/badge/Python-3.14+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/LangChain-Deep_Agents-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)](https://docs.langchain.com/oss/python/deepagents/overview)
[![License](https://img.shields.io/badge/License-Apache_2.0-D22128?style=for-the-badge&logo=apache&logoColor=white)](LICENSE)

[Getting Started](#getting-started-guide) · [Running the Agents](#running-the-agents) · [Environment Variables](#5-set-up-environment-variables) · [Tests](#tests)

<br>

<img src="image/dante_e_virgilio_nella_nebbia.png" alt="Dante e Virgilio nella nebbia">

<sub><i>«Trasumanar significar per verba non si poria»</i><br>Dante coined <b>trasumanar</b> in the Paradiso (I, 70) for going beyond the human: passing the limits of what we can understand, something words cannot describe.</sub>

</div>

<br>

## Highlights

| | |
| --- | --- |
| **Three interfaces** | A terminal CLI, a claude.ai-style web chat and a tracing dashboard, all on top of the same agents. |
| **Subagents** | The main agent delegates work to subagents and you watch each step live. |
| **Local tracing** | Every run is recorded as plain JSON: LLM calls, tool calls, tokens, cost and errors. Nothing leaves your machine. |
| **Multiple providers** | Anthropic, OpenAI, Gemini and Groq models, chosen per agent as `provider:model`. |

## Built with

<div align="center">

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Anthropic](https://img.shields.io/badge/Anthropic-D97757?style=flat-square&logo=anthropic&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat-square&logo=openai&logoColor=white)
![Pinecone](https://img.shields.io/badge/Pinecone-000000?style=flat-square&logo=pinecone&logoColor=white)
![Tavily](https://img.shields.io/badge/Tavily-search-4B6BFB?style=flat-square)
![uv](https://img.shields.io/badge/uv-DE5FE9?style=flat-square&logo=uv&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)

</div>

Agents run on `deepagents` and LangChain, models come from Anthropic and OpenAI, retrieval uses a Pinecone vector store, web search goes through Tavily, and dependencies are managed with `uv`.

---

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

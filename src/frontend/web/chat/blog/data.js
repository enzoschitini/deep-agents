/** Categorias e posts de exemplo do blog (conteúdo de mentira, só para exercitar o layout). Imagens: pasta `image/` da raiz. */

export const CATEGORIES = [
  {
    id: "mcp", name: "MCP", color: "#d97757", image: "collage_classico_di_paesaggi_e_statue_antiche.png", position: "50% 40%",
    blurb: "The Model Context Protocol: servers, tools, resources and the plumbing that lets a model reach your world.",
  },
  {
    id: "models", name: "Models", color: "#6a9bcc", image: "volto_con_gigli_e_capelli_dorati.jpeg", position: "50% 30%",
    blurb: "Claude, GPT, Gemini and the open ones: what each is good at, what it costs and how to pick.",
  },
  {
    id: "agents", name: "Agents", color: "#7c8f6a", image: "dante_e_virgilio_nella_nebbia.png", position: "50% 50%",
    blurb: "Planning, delegation, subagents and the harness that keeps an agent making sound decisions.",
  },
  {
    id: "retrieval", name: "Retrieval & memory", color: "#a3689b", image: "ritratto_sommerso_tra_ricci_e_bolle.png", position: "50% 45%",
    blurb: "RAG, embeddings, vector stores and every way an agent can remember something.",
  },
  {
    id: "reflections", name: "Reflections", color: "#c9a14a", image: "la_morte_di_socrate.jpeg", position: "50% 35%",
    blurb: "Slower essays on what these systems change, and what they leave exactly where it was.",
  },
];

export const AUTHOR = { name: "Trasumanar", role: "Notes on AI, agents and the machinery behind them" };

const SAMPLE_BODY = `
Large language models are very good at one thing: continuing text. Everything else, from searching the web to editing a file, has to be **handed to them** from the outside. The Model Context Protocol (MCP) is the standard way of doing that handover.

## The problem it solves

Before MCP, every application wired its tools to every model by hand. Ten tools and three models meant thirty integrations, each with its own schema, its own errors and its own quirks.

> A protocol is a promise that two programs who never met can still understand each other.

With MCP the tool is written once, as a *server*, and any *client* that speaks the protocol can use it.

## The three things a server exposes

| Primitive | What it is | Who decides to use it |
| --- | --- | --- |
| **Tools** | Functions the model can call | The model |
| **Resources** | Data the client can read | The application |
| **Prompts** | Reusable templates | The user |

## A server in a few lines

\`\`\`python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("notes")

@mcp.tool()
def add_note(title: str, text: str) -> str:
    """Save a note and return its id."""
    return save(title, text)

if __name__ == "__main__":
    mcp.run()
\`\`\`

## What to keep in mind

- Describe each tool for a *model*, not for a human: the description is the prompt.
- Return small, structured answers. Long outputs eat the context window.
- Treat every tool call as untrusted input and every result as untrusted output.

### Where this goes next

The next posts in this series build a real server, test it against an agent and look at what happens when two servers disagree.
`;

const draftBody = (title) => `
This is a placeholder article for **${title}**. The layout is real; the text is not.

## Why it matters

A few paragraphs would go here, with the reasoning, an example and the trade-offs. For now this block only exercises the typography of the reading page.

- A point worth making
- Another one, with \`inline code\`
- And a last one

> The full text is coming soon.
`;

const post = (id, fields) => ({ id, slug: id, author: AUTHOR.name, status: "published", seed: true, ...fields });

export const SEED_POSTS = [
  post("mcp-explained", {
    title: "MCP, explained: one protocol between models and your tools",
    excerpt: "Why the Model Context Protocol exists, what a server exposes and how a single integration can serve every client.",
    category: "mcp", image: "collage_classico_di_paesaggi_e_statue_antiche.png", position: "50% 38%", date: "2026-12-03", minutes: 8,
    tags: ["mcp", "tools", "protocol"], featured: true, views: 1840, body: SAMPLE_BODY,
  }),
  post("mcp-server-in-40-lines", {
    title: "Your first MCP server in forty lines",
    excerpt: "From an empty folder to a server an agent can call: tools, descriptions that models actually understand, and a test loop.",
    category: "mcp", image: "occhio_tra_i_fiori_ricamati.png", position: "50% 30%", date: "2026-11-28", minutes: 6,
    tags: ["mcp", "python", "tutorial"], views: 1210,
  }),
  post("mcp-vs-function-calling", {
    title: "MCP or plain function calling? A fair fight",
    excerpt: "Both let a model use tools. The difference shows up when you have more than one client, more than one team, or a tool you want to keep.",
    category: "mcp", image: "la_morte_di_socrate.jpeg", position: "50% 55%", date: "2026-11-19", minutes: 7,
    tags: ["mcp", "function-calling"], views: 960,
  }),
  post("choosing-a-model", {
    title: "How to choose a model: a practical map",
    excerpt: "Quality, latency, price and context length pull in different directions. A way to decide without reading forty benchmarks.",
    category: "models", image: "volto_con_gigli_e_capelli_dorati.jpeg", position: "50% 28%", date: "2026-12-01", minutes: 9,
    tags: ["claude", "gpt", "gemini", "cost"], views: 2210,
  }),
  post("reasoning-models-cost", {
    title: "Reasoning models and the cost of thinking",
    excerpt: "Extra thinking tokens buy better answers on hard problems and nothing at all on easy ones. How to tell which is which.",
    category: "models", image: "ritratto_sommerso_tra_ricci_e_bolle.png", position: "40% 50%", date: "2026-11-22", minutes: 7,
    tags: ["reasoning", "tokens", "cost"], views: 1480,
  }),
  post("small-models-big-jobs", {
    title: "Small models, big jobs",
    excerpt: "Routing the easy 80% of requests to a cheap model changes the economics of an agent. Where the line usually falls.",
    category: "models", image: "collage_classico_di_paesaggi_e_statue_antiche.png", position: "20% 60%", date: "2026-11-11", minutes: 5,
    tags: ["routing", "cost"], views: 730,
  }),
  post("anatomy-of-a-harness", {
    title: "Anatomy of an agent harness",
    excerpt: "The loop around the model decides more than the model does: planning, tools, limits, memory and when to stop.",
    category: "agents", image: "dante_e_virgilio_nella_nebbia.png", position: "50% 45%", date: "2026-11-30", minutes: 10,
    tags: ["harness", "planning", "limits"], views: 2680,
  }),
  post("subagents-when-to-split", {
    title: "Subagents: when splitting the work actually helps",
    excerpt: "Delegation costs tokens and adds failure modes. Three situations where it pays for itself, and two where it does not.",
    category: "agents", image: "occhio_tra_i_fiori_ricamati.png", position: "50% 62%", date: "2026-11-15", minutes: 8,
    tags: ["subagents", "delegation"], views: 1320,
  }),
  post("evaluating-agents", {
    title: "Evaluating an agent without fooling yourself",
    excerpt: "Traces, small fixed task sets and one honest question: would you trust this run if you had not written the prompt?",
    category: "agents", image: "ritratto_sommerso_tra_ricci_e_bolle.png", position: "70% 40%", date: "2026-11-05", minutes: 9,
    tags: ["evals", "tracing"], views: 1090,
  }),
  post("rag-what-moves-quality", {
    title: "RAG: what really moves the quality",
    excerpt: "Chunking, embeddings and rerankers get the attention. The boring parts, like cleaning the source, usually matter more.",
    category: "retrieval", image: "ritratto_sommerso_tra_ricci_e_bolle.png", position: "50% 52%", date: "2026-11-26", minutes: 11,
    tags: ["rag", "embeddings", "chunking"], views: 1960,
  }),
  post("vector-store-or-files", {
    title: "Vector store or plain files for agent memory?",
    excerpt: "A folder of Markdown files goes surprisingly far. Where it stops, and what a vector store buys you after that.",
    category: "retrieval", image: "volto_con_gigli_e_capelli_dorati.jpeg", position: "50% 70%", date: "2026-11-09", minutes: 6,
    tags: ["memory", "pinecone", "files"], views: 870,
  }),
  post("going-beyond-the-human", {
    title: "Trasumanar: going beyond the human",
    excerpt: "Dante invented a verb for what words cannot describe. A reflection on assistants, understanding and the limits of both.",
    category: "reflections", image: "dante_e_virgilio_nella_nebbia.png", position: "50% 70%", date: "2026-11-24", minutes: 6,
    tags: ["essay", "dante"], views: 640,
  }),
  post("socrates-and-the-prompt", {
    title: "Socrates would have asked better prompts",
    excerpt: "The method of questions is a good way to talk to a model: short, honest, and unafraid to say that you do not know.",
    category: "reflections", image: "la_morte_di_socrate.jpeg", position: "50% 40%", date: "2026-10-30", minutes: 5,
    tags: ["essay", "prompting"], views: 520,
  }),
].map((item) => ({ ...item, body: item.body ?? draftBody(item.title) }));

# Kafka-Aware Architecture Assistant

A conversational agent that takes a system design question as input and returns
architecture recommendations grounded in event-driven and Kafka best practices.

Built with LangChain, Claude, and a small local RAG corpus over four
hand-curated knowledge base documents covering event sourcing & CQRS, stream
processing, microservices choreography, and schema evolution.

---

## Why this exists

Most LLMs will happily answer "should I use event sourcing?" with a generic
list of pros and cons. This agent does something different:

- **Grounds answers in a curated knowledge base** of architecture patterns and
  anti-patterns, retrieved via RAG.
- **Pushes back on bad ideas.** If you propose a "shared events topic for the
  whole company," it explains why that's an anti-pattern and offers the
  alternative.
- **Asks for missing context** instead of producing generic advice. Scale,
  team size, latency budget, and consistency needs change the answer.
- **Maintains conversation memory** so you can iterate on a design across
  several turns.

---

## Architecture

```
┌─────────────┐    ┌──────────────────────────────┐    ┌──────────────┐
│   CLI       │───▶│  ArchitectAgent              │───▶│  Claude API  │
│  (main.py)  │    │  (LangChain tool-calling     │    │  (Sonnet)    │
└─────────────┘    │   agent + chat history)      │    └──────────────┘
                   └──────────────┬───────────────┘
                                  │ tool calls
                       ┌──────────┴──────────┐
                       ▼                     ▼
            ┌───────────────────┐  ┌────────────────────────┐
            │ search_kafka_     │  │ analyze_architecture_  │
            │ patterns          │  │ tradeoffs              │
            └─────────┬─────────┘  └────────────────────────┘
                      │
                      ▼
            ┌───────────────────┐
            │  FAISS index      │
            │  (local, on disk) │
            └─────────┬─────────┘
                      │ embeddings via
                      ▼ MiniLM-L6-v2 (CPU)
            ┌───────────────────┐
            │  knowledge_base/  │
            │  *.md             │
            └───────────────────┘
```

---

## Quickstart

### 1. Install
```bash
git clone <this-repo>
cd kafka-architect-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure
```bash
cp .env.example .env
# Edit .env and paste your ANTHROPIC_API_KEY
```

Get a key at <https://console.anthropic.com/>.

### 3. Run
```bash
# Interactive chat
python -m src.main

# One-shot question
python -m src.main "Should I use Kafka Streams or Flink for fraud detection?"

# Force a rebuild of the FAISS index (after editing knowledge_base/*.md)
python -m src.main --rebuild-index
```

The first run takes ~30 seconds to download the embedding model and build
the FAISS index. Subsequent runs are instant — the index is cached in
`.faiss_index/`.

---

## Project layout

```
kafka-architect-agent/
├── knowledge_base/            ← RAG corpus (markdown)
│   ├── 01_event_sourcing_cqrs.md
│   ├── 02_stream_processing.md
│   ├── 03_microservices_choreography.md
│   └── 04_schema_evolution.md
├── src/
│   ├── agent.py               ← agent wiring (LLM + tools + memory)
│   ├── tools.py               ← LangChain @tool definitions
│   ├── rag_store.py           ← FAISS + sentence-transformers
│   └── main.py                ← CLI
├── examples/
│   └── sample_questions.md    ← prompts that exercise the agent
├── requirements.txt
├── .env.example
└── README.md
```

---

## Extending the knowledge base

Drop new markdown files into `knowledge_base/`, then run
`python -m src.main --rebuild-index`. Use `##` and `###` headers — the loader
splits on them and preserves them as metadata, which improves retrieval
relevance.

Recommended structure for new docs:
1. **What is it** (one-paragraph definition)
2. **When to use it** / **When not to use it**
3. **Critical implementation details**
4. **Common pitfalls**
5. **Reference pattern** (ASCII diagram or code)

---

## Adding new tools

Tools are defined in `src/tools.py` using LangChain's `@tool` decorator. To add
a new one:

1. Write a function with a clear docstring (the agent reads it to decide when
   to call your tool).
2. Add it to the `TOOLS` list at the bottom of `tools.py`.
3. No agent changes needed — `create_tool_calling_agent` picks them up
   automatically.

Ideas for next tools:
- `validate_event_schema` — check a proposed Avro/JSON schema against
  evolution rules.
- `estimate_kafka_capacity` — rough sizing given throughput + retention.
- `lookup_kip` — fetch a Kafka Improvement Proposal by number.

---

## Known limitations (this is a POC)

- **Knowledge base is small.** Four documents, hand-written. For production
  use, you'd want dozens of docs covering specific Kafka client behaviors,
  Confluent Platform features, and deployment topologies.
- **No streaming responses.** Responses arrive in a single block. Easy to add
  with `executor.astream_events`.
- **No web UI.** CLI only. Streamlit or FastAPI + a small React front-end is
  ~50 lines away.
- **Single-user memory.** Conversation history is in-process. Use Redis or
  a database for multi-session deployments.
- **No evaluation harness.** A real version should have a pinned set of
  questions with expected behaviors (tool calls, key claims) checked in CI.

---

## License

MIT — do whatever you want, no warranty.

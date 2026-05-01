"""
Tools exposed to the LangChain agent.

The agent decides when to call these. Keep them small, single-purpose, and
return clean strings — agents reason better over compact tool outputs.
"""

from typing import List

from langchain_core.tools import tool

from src.rag_store import search


@tool
def search_kafka_patterns(query: str) -> str:
    """
    Search the Kafka architecture knowledge base for relevant patterns,
    trade-offs, and implementation guidance.

    Use this whenever the user's question mentions event-driven systems,
    streaming, microservices coordination, schemas, or anything that might
    be informed by Kafka best practices. You can call this multiple times
    with different queries to gather different perspectives.

    Args:
        query: A focused search query. Be specific — "stream-stream join
               windowing" returns better results than "Kafka stuff".
    """
    docs = search(query, k=4)
    if not docs:
        return "No relevant knowledge base entries found for that query."

    chunks: List[str] = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "unknown")
        section = doc.metadata.get("section") or doc.metadata.get("doc_title", "")
        header = f"[Result {i} | {source}"
        if section:
            header += f" → {section}"
        header += "]"
        chunks.append(f"{header}\n{doc.page_content}")
    return "\n\n---\n\n".join(chunks)


@tool
def analyze_architecture_tradeoffs(
    pattern_a: str, pattern_b: str, context: str
) -> str:
    """
    Frame a structured comparison between two architectural choices given
    the user's specific context. Returns a prompt-style scaffold the agent
    should fill in using knowledge gathered from search_kafka_patterns.

    Use this when the user is choosing between approaches (e.g.,
    "orchestration vs choreography", "Flink vs Kafka Streams"). Call
    search_kafka_patterns first to gather evidence, then use this to
    structure the comparison.

    Args:
        pattern_a: First architectural pattern or technology.
        pattern_b: Second architectural pattern or technology.
        context:   The user's situation — team size, scale, latency needs,
                   existing stack, compliance requirements, etc.
    """
    return (
        f"Structured trade-off analysis for: {pattern_a} vs {pattern_b}\n"
        f"User context: {context}\n\n"
        "Address each dimension explicitly:\n"
        "  1. Fit to stated context (which constraints favor which option)\n"
        "  2. Operational complexity (deployment, monitoring, on-call burden)\n"
        "  3. Scalability ceiling and failure modes\n"
        "  4. Team learning curve and hiring market\n"
        "  5. Migration / exit cost if the choice turns out wrong\n"
        "  6. Concrete recommendation with the reasoning made explicit\n\n"
        "Ground every claim in the knowledge base evidence already gathered. "
        "If the evidence is silent on a dimension, say so rather than inventing."
    )


# Export the list the agent will receive
TOOLS = [search_kafka_patterns, analyze_architecture_tradeoffs]

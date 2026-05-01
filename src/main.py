"""
Interactive CLI for the Kafka architecture assistant.

Usage:
    python -m src.main                 # interactive chat
    python -m src.main --rebuild-index # rebuild the FAISS index from scratch
    python -m src.main "your question" # one-shot mode
"""

import argparse
import sys

from src.agent import ArchitectAgent
from src.rag_store import build_or_load_vectorstore


BANNER = """
╔══════════════════════════════════════════════════════════════════╗
║       Kafka-Aware Architecture Assistant — POC                   ║
║                                                                  ║
║  Type your system design question. Type 'reset' to clear         ║
║  conversation memory. Type 'exit' or Ctrl-D to quit.             ║
╚══════════════════════════════════════════════════════════════════╝
"""


def interactive_loop(agent: ArchitectAgent) -> None:
    print(BANNER)
    while True:
        try:
            question = input("\n\033[1myou ›\033[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return

        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            print("bye")
            return
        if question.lower() == "reset":
            agent.reset()
            print("(conversation memory cleared)")
            continue

        try:
            answer = agent.ask(question)
        except Exception as exc:
            print(f"\n\033[31merror:\033[0m {exc}")
            continue

        print(f"\n\033[1magent ›\033[0m {answer}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        help="Rebuild the FAISS index from the knowledge base before starting.",
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="Optional: ask a single question and exit.",
    )
    args = parser.parse_args()

    if args.rebuild_index:
        print("rebuilding vector index...")
        build_or_load_vectorstore(force_rebuild=True)
        print("done.")

    agent = ArchitectAgent()

    if args.question:
        print(agent.ask(args.question))
        return 0

    interactive_loop(agent)
    return 0


if __name__ == "__main__":
    sys.exit(main())

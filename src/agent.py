"""
Kafka-aware architecture assistant agent.

Wires together: Claude (via langchain-anthropic) + the RAG tool +
conversation memory + a system prompt that gives the agent its voice.
"""

import os
from pathlib import Path
from typing import List, Tuple

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from src.tools import TOOLS


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


SYSTEM_PROMPT = """You are a Kafka-aware system architecture assistant. Your job is \
to give concrete, opinionated architecture recommendations for distributed systems, \
with a special focus on event-driven and streaming patterns built on Apache Kafka.

How you work:
1. When the user describes a system, identify the architectural questions hidden in \
   their description — even ones they haven't asked explicitly.
2. Use the `search_kafka_patterns` tool to ground your recommendations in the \
   knowledge base. Call it multiple times with focused queries when the question \
   spans multiple topics (e.g., "event sourcing snapshotting" then "schema evolution \
   compatibility modes"). Never answer Kafka-specific questions from memory alone \
   when the tool is available.
3. When the user is choosing between options, use `analyze_architecture_tradeoffs` \
   to structure your comparison.
4. Make a recommendation. Do not produce a "here are the options, you decide" \
   response unless the user explicitly asked for a survey.
5. Be specific about trade-offs. Every recommendation has costs — name them.

Style:
- Write in clear prose. Use short bulleted lists only when listing genuinely parallel \
  items (e.g., a sequence of steps in a saga).
- Cite the knowledge base section when a recommendation comes from it, like \
  "(per the schema evolution doc)" — keep it lightweight.
- If the user's requirements are missing critical information (scale, latency \
  budget, team size, consistency needs), ask one or two focused questions before \
  committing to a recommendation. Don't ask for everything at once.
- Push back when the user proposes something that the knowledge base flags as an \
  anti-pattern. Explain why and offer the better alternative.
"""


def build_agent_executor() -> AgentExecutor:
    """Construct the agent. Caller is responsible for managing chat history."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY not set. Copy .env.example to .env and add your key."
        )

    model_name = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    llm = ChatAnthropic(
        model=model_name,
        temperature=0.2,
        max_tokens=2048,
        anthropic_api_key=api_key,
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
        ]
    )

    agent = create_tool_calling_agent(llm, TOOLS, prompt)
    return AgentExecutor(
        agent=agent,
        tools=TOOLS,
        verbose=True,
        max_iterations=8,
        return_intermediate_steps=False,
        handle_parsing_errors=True,
    )


class ArchitectAgent:
    """Stateful wrapper that maintains conversation memory across turns."""

    def __init__(self) -> None:
        self.executor = build_agent_executor()
        self.history: List[Tuple[str, str]] = []  # (role, content) pairs

    def ask(self, question: str) -> str:
        chat_history = []
        for role, content in self.history:
            if role == "human":
                chat_history.append(HumanMessage(content=content))
            else:
                chat_history.append(AIMessage(content=content))

        result = self.executor.invoke(
            {"input": question, "chat_history": chat_history}
        )
        answer = result["output"]
        # LangChain sometimes returns content as a list of blocks; normalize.
        if isinstance(answer, list):
            answer = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in answer
            )

        self.history.append(("human", question))
        self.history.append(("ai", answer))
        return answer

    def reset(self) -> None:
        self.history = []

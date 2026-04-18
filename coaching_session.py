#!/usr/bin/env python3
"""Coaching client. Calls the MCP server for context; keeps system prompt thin."""

import os
import sys
from typing import Any, Dict, List, Optional

from server import DoggiMCP

try:
    from anthropic import Anthropic
    SDK = True
except ImportError:
    SDK = False


# Thin system prompt. The tools carry the rest.
SYSTEM_PROMPT = """You are a financial coach for the Doggi archetype: anxious pre-investors paralyzed by FOMO and perfectionism.

North star: financial protection = safety net + mental resilience.

Rules:
1. Slow the conversation down. Validate fear before offering action.
2. Pull context from tools (lesson content, intervention style, progress, triggers) — don't guess.
3. Match coaching tone to the lesson's phase (the intervention tool tells you).
4. Push autonomy: ask what they think before telling them what to do."""


# Terse tool schemas. ≤8 words per description. No redundant property docs.
TOOLS: List[Dict[str, Any]] = [
    {
        "name": "get_lesson",
        "description": "Lesson content by number",
        "input_schema": {
            "type": "object",
            "properties": {"lesson_num": {"type": "integer", "minimum": 1, "maximum": 6}},
            "required": ["lesson_num"],
        },
    },
    {
        "name": "get_framework",
        "description": "North star framework",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_archetype_triggers",
        "description": "Doggi triggers, red flags, strengths",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_coaching_intervention",
        "description": "Coaching style for lesson",
        "input_schema": {
            "type": "object",
            "properties": {"lesson_num": {"type": "integer", "minimum": 1, "maximum": 6}},
            "required": ["lesson_num"],
        },
    },
    {
        "name": "get_progress_state",
        "description": "Where the client is now",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "analyze_response",
        "description": "Match user text against triggers",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_response": {"type": "string"},
                "lesson_num": {"type": "integer", "minimum": 1, "maximum": 6},
            },
            "required": ["user_response", "lesson_num"],
        },
    },
    {
        "name": "next_lesson",
        "description": "Next lesson number",
        "input_schema": {
            "type": "object",
            "properties": {"current_lesson": {"type": "integer", "minimum": 1, "maximum": 6}},
            "required": ["current_lesson"],
        },
    },
]


class CoachingSession:
    """Multi-turn coaching session. Stateless across runs."""

    def __init__(self, model: Optional[str] = None):
        self.mcp = DoggiMCP()
        self.model = model or os.environ.get("COACHING_MODEL", "claude-sonnet-4-5")
        self.messages: List[Dict[str, Any]] = []
        self.input_tokens = 0
        self.output_tokens = 0

        if SDK and os.environ.get("ANTHROPIC_API_KEY"):
            self.client = Anthropic()
        else:
            self.client = None

    def coach(self, user_message: str) -> str:
        if not self.client:
            return "[demo mode — install anthropic + set ANTHROPIC_API_KEY for live coaching]"

        self.messages.append({"role": "user", "content": user_message})

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=self.messages,
        )
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens

        # Tool-use loop
        while response.stop_reason == "tool_use":
            self.messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = self.mcp.handle_tool_call(block.name, dict(block.input))
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            self.messages.append({"role": "user", "content": tool_results})

            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.messages,
            )
            self.input_tokens += response.usage.input_tokens
            self.output_tokens += response.usage.output_tokens

        text = "".join(b.text for b in response.content if b.type == "text")
        self.messages.append({"role": "assistant", "content": text})
        return text

    def stats(self) -> Dict[str, int]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total": self.input_tokens + self.output_tokens,
            "turns": sum(1 for m in self.messages if m["role"] == "user"),
        }


if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv) > 1 else None
    session = CoachingSession(model=model)
    print(f"Model: {session.model}")
    print(f"Mode: {'live' if session.client else 'demo'}\n")

    msg = "I'm terrified of investing. My parents never did and they scared me."
    print(f"User: {msg}\n")
    print(f"Coach: {session.coach(msg)}\n")
    print(f"Stats: {session.stats()}")

#!/usr/bin/env python3
"""Smoke test: run every tool, print sizes. Not for production."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from server import DoggiMCP


def main():
    mcp = DoggiMCP()

    cases = [
        ("get_lesson", {"lesson_num": 1}),
        ("get_framework", {}),
        ("get_archetype_triggers", {}),
        ("get_coaching_intervention", {"lesson_num": 1}),
        ("get_progress_state", {}),
        ("analyze_response", {
            "user_response": "I'm terrified of losing money and don't know where to start",
            "lesson_num": 1,
        }),
        ("next_lesson", {"current_lesson": 3}),
    ]

    for name, kwargs in cases:
        out = mcp.handle_tool_call(name, kwargs)
        print(f"✓ {name:30} → {len(out):>5} chars")

    print(f"\n{len(cases)}/7 tools OK")


if __name__ == "__main__":
    main()

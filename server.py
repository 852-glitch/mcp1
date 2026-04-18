#!/usr/bin/env python3
"""Doggi MCP coaching server. Reads curriculum from disk; no embedded copies."""

import json
import os
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).parent
DATA = ROOT / "data"
LESSONS = ROOT / "lessons"


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class DoggiMCP:
    """8 tools, all just-in-time from disk. No embedded constants."""

    def _valid_lesson(self, n: Any) -> int:
        """Coerce + bound-check. Defends against path traversal and bad input."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise ValueError("lesson_num must be an integer")
        if not 1 <= n <= 6:
            raise ValueError("lesson_num must be 1–6")
        return n

    def get_lesson(self, lesson_num: int) -> str:
        n = self._valid_lesson(lesson_num)
        return _read_text(LESSONS / f"lesson{n}.md")

    def get_framework(self) -> str:
        return _read_text(DATA / "framework.md")

    def get_archetype_triggers(self) -> str:
        d = _read_json(DATA / "archetype.json")
        # Return the slice that actually informs coaching; drop flavor text.
        return json.dumps({
            "archetype": d["archetype"],
            "triggers": d["triggers"],
            "red_flags": d.get("red_flags", []),
            "strengths": d.get("strengths", []),
        })

    def get_coaching_intervention(self, lesson_num: int) -> str:
        n = self._valid_lesson(lesson_num)
        d = _read_json(DATA / "interventions.json")
        return json.dumps(d["interventions"][str(n)])

    def get_progress_state(self) -> str:
        # In production, swap this for a DB query keyed by client id.
        return _read_text(DATA / "progress_state.json")

    MAX_RESPONSE_CHARS = 10_000  # Cap to prevent giant-payload DoS over HTTP.

    def analyze_response(self, user_response: str, lesson_num: int) -> str:
        """Match user text against archetype triggers + red flags. Real signal."""
        n = self._valid_lesson(lesson_num)
        if not isinstance(user_response, str):
            raise ValueError("user_response must be a string")
        if len(user_response) > self.MAX_RESPONSE_CHARS:
            raise ValueError(f"user_response exceeds {self.MAX_RESPONSE_CHARS} chars")

        arch = _read_json(DATA / "archetype.json")
        text = user_response.lower()

        # Common words that pass the length filter but carry no signal.
        STOPWORDS = {"about", "their", "those", "these", "would", "could",
                     "should", "after", "before", "while", "every", "other",
                     "asks", "wants", "says", "tells"}

        def keywords(s: str, take: int) -> list:
            return [w for w in (w.strip("',.()") for w in s.lower().split())
                    if len(w) > 4 and w not in STOPWORDS][:take]

        triggers_hit = [
            name for name, trig in arch["triggers"].items()
            if any(kw in text for kw in keywords(trig["signal"], 6))
        ]

        red_flags_hit = [
            rf for rf in arch.get("red_flags", [])
            if any(kw in text for kw in keywords(rf, 3))
        ]

        return json.dumps({
            "lesson": n,
            "triggers_present": triggers_hit,
            "red_flags_present": red_flags_hit,
        })

    def next_lesson(self, current_lesson: int) -> str:
        n = self._valid_lesson(current_lesson)
        return json.dumps({"current": n, "next": n + 1 if n < 6 else None})

    # Tool registry + dispatcher
    HANDLERS = {
        "get_lesson": "get_lesson",
        "get_framework": "get_framework",
        "get_archetype_triggers": "get_archetype_triggers",
        "get_coaching_intervention": "get_coaching_intervention",
        "get_progress_state": "get_progress_state",
        "analyze_response": "analyze_response",
        "next_lesson": "next_lesson",
    }

    def handle_tool_call(self, name: str, kwargs: Dict[str, Any]) -> str:
        method = self.HANDLERS.get(name)
        if not method:
            return json.dumps({"error": f"unknown tool: {name}"})
        try:
            return getattr(self, method)(**kwargs)
        except (ValueError, TypeError, KeyError, FileNotFoundError) as e:
            return json.dumps({"error": str(e)})

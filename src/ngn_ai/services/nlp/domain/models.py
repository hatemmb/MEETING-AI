from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True, frozen=True)
class ActionItem:
    task: str
    owner: str = "Unknown"
    due_date: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"task": self.task, "owner": self.owner}
        if self.due_date is not None:
            d["due_date"] = self.due_date
        return d


@dataclass(slots=True, frozen=True)
class MeetingSummary:
    """Structured output from the NLP stage.

    Produced by Claude (claude-sonnet-4-6) from the meeting transcript.
    """

    summary: str
    key_points: list[str]
    action_items: list[ActionItem]
    sentiment: str  # "positive" | "neutral" | "negative"

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "key_points": self.key_points,
            "action_items": [a.to_dict() for a in self.action_items],
            "sentiment": self.sentiment,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "MeetingSummary":
        action_items = [
            ActionItem(
                task=str(a.get("task", "")),
                owner=str(a.get("owner", "Unknown")),
                due_date=a.get("due_date"),
            )
            for a in d.get("action_items", [])
        ]
        return cls(
            summary=str(d.get("summary", "")),
            key_points=[str(k) for k in d.get("key_points", [])],
            action_items=action_items,
            sentiment=str(d.get("sentiment", "neutral")),
        )


@dataclass(slots=True)
class NLPTask:
    ai_job_id: str
    transcript: str
    diarization: dict[str, Any] | None = None
    extra: dict[str, Any] = field(default_factory=dict)

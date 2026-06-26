from __future__ import annotations

import json

import httpx
import structlog

from ..domain.errors import SummarisationAPIError
from ..domain.models import MeetingSummary, NLPTask
from ..ports.summariser import SummariserPort

logger = structlog.get_logger()

_SYSTEM_PROMPT = """\
You are a meeting analyst. Read the transcript and return a JSON object with this exact structure:

{
  "summary": "2-4 sentence overview of what was discussed",
  "key_points": ["point 1", "point 2", "..."],
  "action_items": [
    {"task": "what to do", "owner": "who does it", "due_date": "date or null"}
  ],
  "sentiment": "positive or neutral or negative"
}

Rules:
- key_points: 3-7 items, keep each short
- action_items: only include tasks that were clearly assigned
- Return only the JSON, no markdown, no explanation
"""


class OpenRouterSummariser(SummariserPort):
    """Calls OpenRouter chat completions (Gemini) to summarize meeting transcripts."""

    def __init__(self, api_key: str, model: str, base_url: str) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")

    async def summarise(self, task: NLPTask) -> MeetingSummary:
        prompt = self._build_prompt(task)

        logger.info(
            "nlp_api_request",
            event_type="nlp.api_request",
            model=self._model,
            ai_job_id=task.ai_job_id,
        )

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self._model,
                        "messages": [
                            {"role": "system", "content": _SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise SummarisationAPIError(
                task.ai_job_id,
                f"OpenRouter API error {exc.response.status_code}: {exc.response.text[:200]}",
            ) from exc
        except httpx.RequestError as exc:
            raise SummarisationAPIError(
                task.ai_job_id,
                f"OpenRouter connection error: {exc}",
            ) from exc

        data = resp.json()
        raw_text: str = data["choices"][0]["message"]["content"]

        logger.info(
            "nlp_api_response",
            event_type="nlp.api_response",
            ai_job_id=task.ai_job_id,
            model=self._model,
        )

        return self._parse_response(task.ai_job_id, raw_text)

    def _build_prompt(self, task: NLPTask) -> str:
        parts = [f"Transcript:\n\n{task.transcript}"]
        if task.diarization and not task.diarization.get("is_stub"):
            speakers = json.dumps(task.diarization.get("speakers", []), indent=2)
            parts.append(f"\nSpeakers:\n{speakers}")
        return "\n".join(parts)

    def _parse_response(self, ai_job_id: str, raw: str) -> MeetingSummary:
        cleaned = raw.strip()
        # Strip markdown code fences if the model adds them
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            cleaned = "\n".join(line for line in lines if not line.startswith("```")).strip()

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise SummarisationAPIError(
                ai_job_id,
                f"Model returned non-JSON: {exc}. Raw (first 200): {raw[:200]}",
            ) from exc

        try:
            return MeetingSummary.from_dict(parsed)
        except Exception as exc:
            raise SummarisationAPIError(
                ai_job_id,
                f"Could not parse response into MeetingSummary: {exc}",
            ) from exc

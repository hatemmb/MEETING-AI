"""Anthropic summariser adapter.

Uses claude-sonnet-4-6 (via the Anthropic SDK) to extract structured
meeting insights from a transcript: summary, key points, action items,
and overall sentiment.

The model is prompted with a JSON schema so the response is reliably
parseable without fragile regex or post-processing.
"""

from __future__ import annotations

import json

import anthropic
import structlog
from anthropic.types import TextBlock

from ..domain.errors import SummarisationAPIError
from ..domain.models import MeetingSummary, NLPTask
from ..ports.summariser import SummariserPort

logger = structlog.get_logger()

_SYSTEM_PROMPT = """\
You are an expert meeting analyst. Analyse the meeting transcript provided and
return a JSON object with exactly the following structure — no markdown, no
prose, just valid JSON:

{
  "summary": "<2-4 sentence executive summary of the meeting>",
  "key_points": [
    "<concise key point>",
    ..
  ],
  "action_items": [
    {
      "task": "<specific action item>",
      "owner": "<person responsible, or 'Unknown' if not mentioned>",
      "due_date": "<due date if mentioned, otherwise null>"
    },
    ..
  ],
  "sentiment": "<one of: positive | neutral | negative>"
}

Rules:
- key_points: 3-7 items, each under 25 words
- action_items: include only clearly assigned tasks; omit vague intentions
- sentiment: reflect the overall tone of the meeting
- Return ONLY the JSON object, no surrounding text or code fences
"""


class AnthropicSummariser(SummariserPort):
    """Summarises meeting transcripts using Claude via the Anthropic SDK."""

    def __init__(self, api_key: str, model: str, *, max_tokens: int = 2048) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens

    async def summarise(self, task: NLPTask) -> MeetingSummary:
        user_content = self._build_user_prompt(task)

        logger.info(
            "anthropic_summarise_request",
            event_type="nlp.api_request",
            model=self._model,
            ai_job_id=task.ai_job_id,
            transcript_length=len(task.transcript),
        )

        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_content}],
            )
        except anthropic.APIStatusError as exc:
            raise SummarisationAPIError(
                task.ai_job_id,
                f"Anthropic API error {exc.status_code}: {exc.message}",
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise SummarisationAPIError(
                task.ai_job_id,
                f"Anthropic connection error: {exc}",
            ) from exc
        except anthropic.RateLimitError as exc:
            raise SummarisationAPIError(
                task.ai_job_id,
                f"Anthropic rate limit exceeded: {exc}",
            ) from exc

        first = response.content[0] if response.content else None
        if not isinstance(first, TextBlock):
            raise SummarisationAPIError(
                task.ai_job_id,
                f"Unexpected response block type from Anthropic: {type(first).__name__}",
            )
        raw_text = first.text
        logger.info(
            "anthropic_summarise_response",
            event_type="nlp.api_response",
            ai_job_id=task.ai_job_id,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

        return self._parse_response(task.ai_job_id, raw_text)

    def _build_user_prompt(self, task: NLPTask) -> str:
        parts = [f"Meeting transcript:\n\n{task.transcript}"]
        if task.diarization and not task.diarization.get("is_stub"):
            speaker_info = json.dumps(task.diarization.get("speakers", []), indent=2)
            parts.append(f"\nIdentified speakers:\n{speaker_info}")
        return "\n".join(parts)

    def _parse_response(self, ai_job_id: str, raw: str) -> MeetingSummary:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            cleaned = "\n".join(line for line in lines if not line.startswith("```")).strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise SummarisationAPIError(
                ai_job_id,
                f"Claude returned non-JSON response: {exc}. Raw (first 200 chars): {raw[:200]}",
            ) from exc

        try:
            return MeetingSummary.from_dict(data)
        except Exception as exc:
            raise SummarisationAPIError(
                ai_job_id,
                f"Failed to parse Claude response into MeetingSummary: {exc}",
            ) from exc

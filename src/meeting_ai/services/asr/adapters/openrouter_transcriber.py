"""OpenRouter transcription adapter.

Calls the OpenRouter audio transcription API (OpenAI-compatible) using the
configured ASR model (default: qwen/qwen3-asr-flash-2026-02-10).

Audio must be provided as a presigned URL in the audio_ref field.
The worker downloads the bytes directly and sends them to OpenRouter.
"""

from __future__ import annotations

import httpx
import structlog

from ..domain.errors import AudioDownloadError, TranscriptionAPIError
from ..domain.models import AudioRef, TranscriptionResult
from ..ports.transcriber import TranscriberPort

logger = structlog.get_logger()

_TRANSCRIPTION_ENDPOINT = "{base_url}/audio/transcriptions"


class OpenRouterTranscriber(TranscriberPort):
    """Transcribes audio via OpenRouter's audio transcription endpoint."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        *,
        timeout_seconds: float = 120.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._endpoint = _TRANSCRIPTION_ENDPOINT.format(base_url=base_url.rstrip("/"))
        self._timeout = timeout_seconds

    async def transcribe(
        self,
        audio_ref: AudioRef,
        *,
        language_hint: str | None = None,
    ) -> TranscriptionResult:
        audio_bytes, filename = await self._fetch_audio(audio_ref)

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "HTTP-Referer": "https://github.com/meeting-ai/meeting-intelligence",
            "X-Title": "Meeting AI Services",
        }

        data: dict[str, str] = {"model": self._model}
        if language_hint:
            data["language"] = language_hint

        logger.info(
            "openrouter_transcription_request",
            event_type="asr.api_request",
            model=self._model,
            filename=filename,
            language_hint=language_hint,
        )

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    self._endpoint,
                    headers=headers,
                    files={"file": (filename, audio_bytes, "audio/mpeg")},
                    data=data,
                )
        except httpx.TimeoutException as exc:
            raise TranscriptionAPIError("unknown", f"OpenRouter request timed out: {exc}") from exc
        except httpx.RequestError as exc:
            raise TranscriptionAPIError("unknown", f"OpenRouter request error: {exc}") from exc

        if response.status_code != 200:
            body = response.text[:500]
            raise TranscriptionAPIError(
                "unknown",
                f"OpenRouter returned HTTP {response.status_code}: {body}",
            )

        result = response.json()
        transcript = result.get("text", "")
        logger.info(
            "openrouter_transcription_success",
            event_type="asr.api_response",
            transcript_length=len(transcript),
        )
        return TranscriptionResult(transcript=transcript)

    async def _fetch_audio(self, audio_ref: AudioRef) -> tuple[bytes, str]:
        if audio_ref.presigned_url is None:
            raise AudioDownloadError(
                "unknown",
                "audio_ref must include a presigned_url; bucket/key references are not supported",
            )
        return await self._download_presigned(audio_ref.presigned_url)

    async def _download_presigned(self, url: str) -> tuple[bytes, str]:
        filename = url.split("?")[0].rsplit("/", 1)[-1] or "audio.mp3"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url)
            if response.status_code != 200:
                raise AudioDownloadError(
                    "unknown",
                    f"Audio download failed with HTTP {response.status_code}",
                )
            return response.content, filename
        except httpx.RequestError as exc:
            raise AudioDownloadError("unknown", f"Audio download error: {exc}") from exc

"""Shared event envelope passed through every Redis queue in the pipeline.

Each pipeline stage reads from its input queue, enriches this dict,
and publishes the updated envelope to the next queue. All fields are
strings or JSON-serialisable primitives so the envelope round-trips
cleanly through Redis (JSON-encoded).
"""

from __future__ import annotations

from typing import Any


class PipelineEvent:
    """Typed envelope helpers for the Redis-based choreography pipeline.

    All queue adapters use plain ``dict[str, Any]`` internally (to keep
    Redis serialisation simple).  This class provides typed factory
    methods and accessor helpers so callers never work with raw string
    keys in service code.
    """

    # ------------------------------------------------------------------ #
    # Required fields present from the very first queue entry             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def create(
        *,
        ai_job_id: str,
        backend_job_id: str,
        tenant_id: str,
        webhook_url: str,
        webhook_secret: str,
        audio_ref: dict[str, str],
        language_hint: str | None = None,
        chunk_manifest: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return {
            "ai_job_id": ai_job_id,
            "backend_job_id": backend_job_id,
            "tenant_id": tenant_id,
            "webhook_url": webhook_url,
            "webhook_secret": webhook_secret,
            "audio_ref": audio_ref,
            "language_hint": language_hint,
            "chunk_manifest": chunk_manifest,
            # Enriched downstream:
            "transcript": None,
            "diarization": None,
            "nlp_result": None,
        }

    # ------------------------------------------------------------------ #
    # Enrichment helpers — each worker calls its stage's method           #
    # ------------------------------------------------------------------ #

    @staticmethod
    def with_transcript(event: dict[str, Any], transcript: str) -> dict[str, Any]:
        return {**event, "transcript": transcript}

    @staticmethod
    def with_diarization(event: dict[str, Any], diarization: dict[str, Any]) -> dict[str, Any]:
        return {**event, "diarization": diarization}

    @staticmethod
    def with_nlp_result(event: dict[str, Any], nlp_result: dict[str, Any]) -> dict[str, Any]:
        return {**event, "nlp_result": nlp_result}

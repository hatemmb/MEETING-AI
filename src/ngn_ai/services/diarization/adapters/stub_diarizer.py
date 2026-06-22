"""Stub diarizer — documented placeholder for real speaker-separation.

Status: NOT IMPLEMENTED
Roadmap: Real diarization requires a specialised model (e.g. pyannote/speaker-diarization-3.1
         or a hosted service such as AssemblyAI diarization). This is intentionally left as a
         transparent pass-through for the MVP. The result envelope is marked ``is_stub=True``
         so downstream consumers can distinguish real from stub diarization output.

See ARCHITECTURE.md § "Known Limitations" for details.
"""

from __future__ import annotations

import structlog

from ..domain.models import DiarizationResult, DiarizationTask
from ..ports.diarizer import DiarizerPort

logger = structlog.get_logger()


class StubDiarizer(DiarizerPort):
    """Pass-through diarizer that returns a single-speaker result without any processing."""

    async def diarize(self, task: DiarizationTask) -> DiarizationResult:
        logger.warning(
            "diarization_stub_active",
            event_type="diarization.stub",
            ai_job_id=task.ai_job_id,
            message=(
                "Diarization is a documented stub: no real speaker separation performed. "
                "The transcript is passed through as a single speaker block."
            ),
        )
        return DiarizationResult.passthrough(task.transcript)

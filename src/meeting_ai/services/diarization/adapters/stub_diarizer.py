from __future__ import annotations

import structlog

from ..domain.models import DiarizationResult, DiarizationTask
from ..ports.diarizer import DiarizerPort

logger = structlog.get_logger()


class StubDiarizer(DiarizerPort):
    # TODO: replace with a real diarization service
    # options: pyannote/speaker-diarization-3.1, AssemblyAI, AWS Transcribe
    # for now this just passes the transcript through without any speaker detection

    async def diarize(self, task: DiarizationTask) -> DiarizationResult:
        logger.info(
            "diarization_not_implemented",
            ai_job_id=task.ai_job_id,
            message="speaker diarization is not implemented yet, passing through",
        )
        return DiarizationResult(speakers=[], segments=[], is_stub=True)

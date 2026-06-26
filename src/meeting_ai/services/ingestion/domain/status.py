from enum import Enum


class JobStatus(str, Enum):
    """Full lifecycle status for a meeting processing job.

    Statuses progress linearly through the pipeline:
    QUEUED → STARTED → ASR_STARTED → ASR_COMPLETED
           → DIARIZATION_STARTED → DIARIZATION_COMPLETED
           → NLP_STARTED → COMPLETED

    Any stage may transition directly to FAILED.
    """

    QUEUED = "QUEUED"
    STARTED = "STARTED"

    ASR_STARTED = "ASR_STARTED"
    ASR_COMPLETED = "ASR_COMPLETED"

    DIARIZATION_STARTED = "DIARIZATION_STARTED"
    DIARIZATION_COMPLETED = "DIARIZATION_COMPLETED"

    NLP_STARTED = "NLP_STARTED"

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

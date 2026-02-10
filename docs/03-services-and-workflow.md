# Step 3: Services and Workflow

## Services
- Ingestion: Accepts job creation and upload requests.
- Orchestrator: Tracks workflow state transitions.
- ASR: Transcription stage (stub).
- Diarization: Speaker separation stage (stub).
- NLP: Summarization/action-item stage (stub).
- Storage: Object storage abstraction for files.

## Workflow (Event-Driven)
1. Job is created by Ingestion.
2. Orchestrator receives events and updates job state.
3. ASR worker processes transcription stage.
4. Diarization worker processes speaker stage.
5. NLP worker processes summary/action items.
6. Completion state is persisted and exposed through APIs/state handling.

## Notes
- In MVP mode, this pipeline executes via in-memory eventing.
- Worker entrypoints exist and can be launched independently when needed.

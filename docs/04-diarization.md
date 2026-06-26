# Diarization

Speaker diarization = figuring out who said what in a transcript.

## Current status: not implemented

Right now the diarization worker just passes events through without doing
anything. The result is always `is_stub: true` with empty speakers and segments.

```python
# diarization/adapters/stub_diarizer.py
class StubDiarizer(DiarizerPort):
    # TODO: replace with a real diarization service
    async def diarize(self, task: DiarizationTask) -> DiarizationResult:
        return DiarizationResult(speakers=[], segments=[], is_stub=True)
```

The downstream NLP step still works fine - it just summarizes without speaker context.

## Why it is a stub

Real diarization needs either:
- **pyannote/speaker-diarization-3.1** - good open source model, needs GPU or
  a hosted version (Pyannote Cloud)
- **AssemblyAI** - their API does transcription + diarization in one call,
  would replace the OpenRouter ASR step too
- **AWS Transcribe** - diarization built into the transcription response

All of these require additional setup or paid APIs that are out of scope for now.
The structure is ready though - just swap out `StubDiarizer` with a real
implementation of `DiarizerPort`.

## What to do when you implement it

1. Create a new adapter in `services/diarization/adapters/`
2. Implement the `DiarizerPort.diarize()` method
3. Update `main.py` to use the new adapter instead of `StubDiarizer`
4. Update the integration test to check for real speaker data

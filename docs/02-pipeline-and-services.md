# Pipeline and Services

## How it works

When you POST to `/api/v1/jobs`, the request goes into a Redis queue. Five workers
pick it up one after the other, each adding to the event envelope and passing it
to the next queue.

```
POST /api/v1/jobs
  -> ingestion queue
     [IngestionWorker] validates input, creates job in Redis
  -> asr queue
     [ASRWorker] downloads audio, calls OpenRouter Qwen3 ASR, gets transcript
  -> diarization queue
     [DiarizationWorker] NOT IMPLEMENTED - just passes through for now
  -> nlp queue
     [NLPWorker] sends transcript to OpenRouter Gemini, gets structured summary
  -> orchestrator queue
     [OrchestratorWorker] marks job COMPLETED, sends final webhook to caller
```

At each stage the worker:
1. Updates job status in Redis
2. Sends a webhook event to the caller (e.g. `asr.started`, `asr.completed`)
3. Publishes the enriched event to the next queue

## Job statuses

```
QUEUED -> STARTED -> ASR_STARTED -> ASR_COMPLETED
       -> DIARIZATION_STARTED -> DIARIZATION_COMPLETED
       -> NLP_STARTED -> COMPLETED
```

Any stage can mark the job `FAILED` and send a `job.failed` webhook.

## What OpenRouter gives us

We use OpenRouter for both AI steps:

- **ASR**: `qwen/qwen3-asr-flash-2026-02-10` - very fast audio transcription
- **NLP**: `google/gemini-2.0-flash-001` - summarization, key points, action items

Single API key covers both. That was a deliberate choice to keep things simple.

## Webhook payload

When a job completes, your webhook gets something like:

```json
{
  "event_type": "job.completed",
  "ai_job_id": "...",
  "backend_job_id": "...",
  "result": {
    "transcript": "Alice: Good morning...",
    "diarization": {"is_stub": true, "speakers": [], "segments": []},
    "nlp": {
      "summary": "...",
      "key_points": ["...", "..."],
      "action_items": [{"task": "...", "owner": "...", "due_date": null}],
      "sentiment": "positive"
    }
  }
}
```

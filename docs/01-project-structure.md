# Project Structure

```
src/
  meeting_ai/
    main.py             # FastAPI app + startup
    settings.py         # all config, reads from .env
    infra/
      logging.py        # structlog setup
      middleware.py     # request ID, access log, rate limit
    contracts/          # shared DTOs between services
    services/
      ingestion/        # HTTP API, job creation, webhook dispatch
      asr/              # audio transcription (OpenRouter Qwen3)
      diarization/      # speaker detection - not implemented yet
      nlp/              # summarization (OpenRouter Gemini)
      orchestrator/     # final stage, marks job complete
      storage/          # saves transcript + summary to MinIO
tests/
  unit/                 # isolated tests, no real I/O
  integration/          # full pipeline with fakeredis
  e2e/                  # HTTP tests against the FastAPI app
```

Each service follows the same structure:
```
service/
  domain/       # models and errors - pure Python, no dependencies
  ports/        # abstract base classes (interfaces)
  adapters/     # actual implementations (Redis, HTTP, OpenRouter...)
  application/  # worker that ties it together
```

This is a hexagonal architecture pattern. The idea is that the domain logic
does not know or care about Redis or HTTP - it only talks to ports (interfaces).
The adapters plug in at startup. Easier to test and swap out later.

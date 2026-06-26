# Storage

The pipeline saves two files per job using [fsspec](https://filesystem-spec.readthedocs.io/), which works with local paths, S3, GCS, and anything else fsspec supports.

| File | Path |
|------|------|
| Transcript (raw ASR text) | `transcripts/{job_id}/transcript.txt` |
| Summary (NLP JSON) | `summaries/{job_id}/summary.json` |

## Configuration

One setting controls where files go:

```env
# local (default)
STORAGE_URL=file:///tmp/meeting-ai

# S3 or S3-compatible (MinIO, Cloudflare R2, etc.)
STORAGE_URL=s3://your-bucket/meeting-ai
```

For S3, also set the standard AWS environment variables — fsspec picks them up automatically via `s3fs`:

```env
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1

# MinIO or other non-AWS endpoint:
AWS_ENDPOINT_URL=http://localhost:9000
```

Install `s3fs` to enable S3 support:
```bash
uv pip install "meeting-ai[s3]"
# or just: pip install s3fs
```

## Local dev

The default `file:///tmp/meeting-ai` just works — no setup needed. Files land in `/tmp/meeting-ai/transcripts/` and `/tmp/meeting-ai/summaries/`.

In the Docker setup, files are written to `/app/storage` and persisted via a named volume (`storage_data`).

## Note on input audio

Audio comes in as presigned URLs in the job request (`audio_ref.presigned_url`). The ASR worker fetches the audio directly from that URL. We don't store input audio — that's the caller's responsibility.

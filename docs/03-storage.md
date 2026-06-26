# Storage

We use MinIO (S3-compatible) to persist two files per job:

| File | Path |
|------|------|
| Transcript (raw text from ASR) | `transcripts/{job_id}/transcript.txt` |
| Summary (JSON from NLP) | `summaries/{job_id}/summary.json` |

## Local setup

docker-compose.yml includes MinIO. After `task docker:up`, the UI is at
http://localhost:9001 (user: minioadmin / pass: minioadmin).

The `MinioStorageAdapter` creates the bucket automatically on startup if it
does not exist.

## Config

```env
S3_ENDPOINT_URL=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET_NAME=meeting-ai
```

In production, point these at a real S3 bucket or a managed MinIO instance.

## Note on input audio

Audio files come in as presigned URLs in the job request (the `audio_ref` field).
The ASR worker downloads them directly from the URL. We do not store input audio
ourselves - that is the caller''s responsibility.

# Step 2: Infrastructure Summary

## Runtime Components
- `app`: FastAPI application process.
- `postgres`: Primary relational database.
- `redis`: Cache/rate-limit backend.
- `minio`: S3-compatible object storage.

## Container Orchestration
Defined in `docker-compose.yml`:
- App exposed on `:8000`.
- Postgres exposed on `:5432`.
- Redis exposed on `:6379`.
- MinIO API on `:9000`, console on `:9001`.

## Data and Storage
- PostgreSQL stores ingestion and orchestrator state.
- MinIO stores files/objects via S3-compatible API.

## Messaging and Execution Model
- Current mode uses in-process event bus for orchestration.
- Worker logic can run embedded in app process in MVP mode.
- Architecture is prepared for external broker replacement later.

## Migrations
- Alembic manages schema changes.
- Migration scripts are located in `migrations/versions`.

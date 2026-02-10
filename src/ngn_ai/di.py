from typing import AsyncIterable

from dishka import Provider, Scope, provide, make_async_container, AsyncContainer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ngn_ai.infra.database import async_session_factory
from ngn_ai.infra.event_bus import EventBus, InProcessEventBus
from ngn_ai.services.ingestion.ports.repository import JobRepository as IngestionRepo
from ngn_ai.services.ingestion.adapters.postgres_repo import JobRepository as PostgresIngestionRepo
from ngn_ai.services.ingestion.application.service import IngestionService
from ngn_ai.services.orchestrator.ports.repository import StateRepository as OrchestratorRepo
from ngn_ai.services.orchestrator.adapters.postgres_repo import PostgresStateRepository as PostgresOrchestratorRepo

# For workers
from ngn_ai.services.orchestrator.worker import OrchestratorWorker
from ngn_ai.services.asr.worker import ASRWorker
from ngn_ai.services.diarization.worker import DiarizationWorker
from ngn_ai.services.nlp.worker import NLPWorker

class AppProvider(Provider):
    def __init__(self):
        super().__init__()
        self.bus = InProcessEventBus()

    @provide(scope=Scope.APP)
    def event_bus(self) -> EventBus:
        return self.bus

    @provide(scope=Scope.REQUEST)
    async def get_db_session(self) -> AsyncIterable[AsyncSession]:
        async with async_session_factory() as session:
            yield session

    @provide(scope=Scope.REQUEST)
    def ingestion_repo(self, session: AsyncSession) -> IngestionRepo:
        return PostgresIngestionRepo(session)
    
    @provide(scope=Scope.REQUEST)
    def orchestrator_repo(self, session: AsyncSession) -> OrchestratorRepo:
        return PostgresOrchestratorRepo(session)

    @provide(scope=Scope.REQUEST)
    def ingestion_service(self, repo: IngestionRepo, bus: EventBus) -> IngestionService:
        return IngestionService(repo, bus)

def get_container() -> AsyncContainer:
    return make_async_container(AppProvider())

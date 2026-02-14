import asyncio

import structlog
from ngn_ai.contracts.events import DiarizationCompletedEvent, NLPCompletedEvent
from ngn_ai.infra.event_bus import EventBus

logger = structlog.get_logger()


class NLPWorker:
    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus

    async def start(self) -> None:
        logger.info("nlp_worker_started")
        self.event_bus.subscribe(DiarizationCompletedEvent, self.handle_diarization)
        while True:
            await asyncio.sleep(1)

    async def handle_diarization(self, event: DiarizationCompletedEvent) -> None:
        logger.info("nlp_processing_job", job_id=str(event.job_id))

        # Simulate NLP
        await asyncio.sleep(2)

        base_path = event.diarization_path.rsplit("/", 1)[0]
        summary_path = f"{base_path}/summary.txt"
        actions_path = f"{base_path}/actions.json"

        logger.info("nlp_completed", job_id=str(event.job_id))

        await self.event_bus.publish(
            NLPCompletedEvent(
                job_id=event.job_id, summary_path=summary_path, action_items_path=actions_path
            )
        )


async def run() -> None:
    # Standalone entrypoint
    from ngn_ai.infra.event_bus import InProcessEventBus

    logger.info("nlp_standalone_starting")
    bus = InProcessEventBus()
    worker = NLPWorker(bus)
    await worker.start()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()

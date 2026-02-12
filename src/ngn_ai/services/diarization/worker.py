import asyncio

import structlog

from ngn_ai.contracts.events import (
    DiarizationCompletedEvent,
    TranscriptionCompletedEvent,
)
from ngn_ai.infra.event_bus import EventBus

logger = structlog.get_logger()

class DiarizationWorker:
    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus

    async def start(self):
        logger.info("diarization_worker_started")
        self.event_bus.subscribe(TranscriptionCompletedEvent, self.handle_transcription)
        while True:
            await asyncio.sleep(1)

    async def handle_transcription(self, event: TranscriptionCompletedEvent):
        logger.info("diarization_processing_job", job_id=str(event.job_id))
        
        # Simulate processing
        await asyncio.sleep(2)
        
        diarization_path = event.transcript_path.replace("transcript.json", "diarization.json")
        
        logger.info("diarization_completed", job_id=str(event.job_id))
        
        await self.event_bus.publish(DiarizationCompletedEvent(
            job_id=event.job_id,
            diarization_path=diarization_path
        ))

async def run():
    # Standalone entrypoint
    from ngn_ai.infra.event_bus import InProcessEventBus
    
    logger.info("diarization_standalone_starting")
    bus = InProcessEventBus()
    worker = DiarizationWorker(bus)
    await worker.start()

def main():
    asyncio.run(run())

if __name__ == "__main__":
    main()

import asyncio

import structlog

from ngn_ai.contracts.events import JobCreatedEvent, TranscriptionCompletedEvent
from ngn_ai.infra.event_bus import EventBus

logger = structlog.get_logger()

class ASRWorker:
    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus

    async def start(self):
        logger.info("asr_worker_started")
        self.event_bus.subscribe(JobCreatedEvent, self.handle_job_created)
        while True:
            await asyncio.sleep(1)

    async def handle_job_created(self, event: JobCreatedEvent):
        logger.info("asr_processing_job", job_id=str(event.job_id))
        
        # Simulate processing time
        await asyncio.sleep(2)
        
        # In real implementation: invoke ASR engine -> upload transcript -> get path
        transcript_path = f"s3://{event.bucket}/{event.job_id}/transcript.json"

        logger.info("asr_completed", job_id=str(event.job_id))
        
        await self.event_bus.publish(TranscriptionCompletedEvent(
            job_id=event.job_id,
            transcript_path=transcript_path
        ))

async def run():
    # Standalone entrypoint
    from ngn_ai.infra.event_bus import InProcessEventBus
    
    logger.info("asr_standalone_starting")
    bus = InProcessEventBus()
    worker = ASRWorker(bus)
    await worker.start()

def main():
    asyncio.run(run())

if __name__ == "__main__":
    main()

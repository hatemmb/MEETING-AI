class QueuePublishError(RuntimeError):
    def __init__(self, ai_job_id: str):
        self.ai_job_id = ai_job_id
        super().__init__(f"failed_to_enqueue_job:{ai_job_id}")

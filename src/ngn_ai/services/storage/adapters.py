import io
from datetime import timedelta

from minio import Minio

from ngn_ai.settings import settings

from .ports import ObjectStoragePort


class MinioAdapter(ObjectStoragePort):
    def __init__(self):
        endpoint = settings.S3_ENDPOINT_URL.replace("http://", "").replace("https://", "")
        self.client = Minio(
            endpoint=endpoint,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            secure=settings.S3_ENDPOINT_URL.startswith("https"),
            region=settings.S3_REGION
        )
        
        # Ensure bucket exists
        # In a real app, this should be done in initialization script, not runtime constructor
        try:
            if not self.client.bucket_exists(settings.S3_BUCKET_NAME):
                self.client.make_bucket(settings.S3_BUCKET_NAME)
        except Exception:
            pass # ignore for now if fails

    async def upload_file(self, file_obj, bucket, key) -> str:
        if isinstance(file_obj, bytes):
            file_obj = io.BytesIO(file_obj)
            
        length = file_obj.getbuffer().nbytes
        self.client.put_object(bucket, key, file_obj, length)
        return f"s3://{bucket}/{key}"

    async def get_presigned_url(self, bucket: str, key: str, expiration: int = 3600) -> str:
        return self.client.get_presigned_url(
            "GET",
            bucket,
            key,
            expires=timedelta(seconds=expiration)
        )

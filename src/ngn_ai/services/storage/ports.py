from abc import ABC, abstractmethod
from typing import BinaryIO, Union


class ObjectStoragePort(ABC):
    @abstractmethod
    async def upload_file(self, file_obj: Union[BinaryIO, bytes], bucket: str, key: str) -> str:
        ...

    @abstractmethod
    async def get_presigned_url(self, bucket: str, key: str, expiration: int = 3600) -> str:
        ...

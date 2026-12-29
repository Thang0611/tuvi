from redis.asyncio import Redis
from redis.exceptions import RedisError


class Cache:
    def __init__(self, host: str, password: str, timeout: float):
        self.client = Redis(
            host=host, password=password, socket_timeout=timeout, socket_connect_timeout=timeout
        )

    async def available(self) -> bool:
        try:
            return bool(await self.client.ping())
        except RedisError, OSError:
            return False

    async def close(self) -> None:
        await self.client.aclose()

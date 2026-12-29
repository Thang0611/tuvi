from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.adapters.worker_status import WorkerSnapshot, read_worker


class Cache:
    def __init__(self, host: str, password: str, timeout: float):
        self.client = Redis(
            host=host,
            password=password,
            socket_timeout=timeout,
            socket_connect_timeout=timeout,
            decode_responses=True,
        )

    async def observe(self, environment: str | None) -> tuple[bool, WorkerSnapshot | None]:
        try:
            if environment is None:
                return bool(await self.client.ping()), None
            return True, await read_worker(self.client, environment)
        except RedisError, OSError, UnicodeError:
            return False, None

    async def close(self) -> None:
        await self.client.aclose()

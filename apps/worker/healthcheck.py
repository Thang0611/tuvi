"""Read the current Redis epoch's last signal without publishing a task."""

import sys

from redis.exceptions import RedisError

from apps.worker.runtime import Settings


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in {"worker", "monitor"}:
        return 2
    try:
        with Settings.load().store() as store:
            return 0 if store.recent(argv[0]) else 1
    except ValueError, OSError, RedisError:
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

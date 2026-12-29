"""One Redis transaction per observation. Only the consumer can mark success."""

from redis import Redis

from src.application.probe import TTL, make_probe, parse_probe

# Redis Lua tostring may round a microsecond timestamp. Persist the full decimal.
_CLOCK = """
local key = KEYS[1]
local epoch = string.match(redis.call('INFO', 'server'), 'run_id:(%x+)')
local t = redis.call('TIME')
local now = tonumber(t[1])*1000000 + tonumber(t[2])
local stamp = string.format('%.0f', now)
local function read(field) return redis.call('HGET', key, field) end
local function write(...)
  redis.call('HSET', key, ...)
  redis.call('EXPIRE', key, 600)
end
local function reset()
  redis.call('DEL', key)
  write('epoch',epoch,'started_us',stamp)
end
"""

_HEARTBEAT = (
    _CLOCK
    + """
if read('epoch') ~= epoch or read('session') ~= ARGV[1] then reset() end
write('session',ARGV[1],'heartbeat_us',stamp)
return 1
"""
)

_RETIRE = (
    _CLOCK
    + """
if read('epoch') == epoch and read('session') == ARGV[1] then reset() end
return 1
"""
)

_CLAIM = (
    _CLOCK
    + """
if read('epoch') ~= epoch then reset() end
local last = tonumber(read('claimed_us'))
if last and now >= last and now-last < 30000000 then return nil end
write('claimed_us',stamp)
return stamp
"""
)

_PUBLISHED = (
    _CLOCK
    + """
if read('epoch') == epoch and read('claimed_us') == ARGV[1] then
  write('published_us',ARGV[1])
end
return 1
"""
)

_RECORD = (
    _CLOCK
    + """
local sent = tonumber(ARGV[2])
if now - sent >= tonumber(ARGV[3]) then return 'expired' end
if sent > now or read('epoch') ~= epoch or read('session') ~= ARGV[1]
   or sent < tonumber(read('started_us')) then return 'stale' end
if redis.call('EXISTS', KEYS[2]) == 1 then return 'duplicate' end
if sent <= tonumber(read('sent_us') or '0') then return 'stale' end
redis.call('SET',KEYS[2],1,'EX',300)
write('sent_us',ARGV[2],'success_us',stamp)
return 'success'
"""
)

_RECENT = (
    _CLOCK
    + """
local last = tonumber(read(ARGV[1]))
if read('epoch') ~= epoch or not last or last > now or now-last >= 60000000 then return 0 end
return 1
"""
)


class ProbeStore:
    def __init__(self, client: Redis, environment: str):
        self.client = client
        self.key = f"tuvi:{environment}:monitor:v1"

    def heartbeat(self, session: str) -> None:
        self.client.eval(_HEARTBEAT, 1, self.key, session)

    def retire(self, session: str) -> None:
        # A delayed shutdown must not erase the replacement worker's signals.
        self.client.eval(_RETIRE, 1, self.key, session)

    def claim(self) -> dict[str, object] | None:
        stamp = self.client.eval(_CLAIM, 1, self.key)
        return make_probe(int(str(stamp))) if stamp is not None else None

    def published(self, payload: object) -> None:
        parsed = parse_probe(payload)
        if parsed is None:
            raise ValueError("Invalid probe")
        self.client.eval(_PUBLISHED, 1, self.key, str(parsed[1]))

    def record(self, payload: object, session: str) -> str:
        parsed = parse_probe(payload)
        if parsed is None:
            return "invalid"
        identifier, sent = parsed
        return str(
            self.client.eval(
                _RECORD,
                2,
                self.key,
                f"{self.key}:seen:{identifier}",
                session,
                str(sent),
                str(TTL * 1_000_000),
            )
        )

    def recent(self, kind: str) -> bool:
        field = {"worker": "heartbeat_us", "monitor": "published_us"}[kind]
        return str(self.client.eval(_RECENT, 1, self.key, field)) == "1"

"""Redis-backed distributed rate limits and inference concurrency leases.

Concurrency is deployment-wide (shared by every API process), with per-user limits.
Leases expire automatically so a crashed process cannot hold a slot forever.
"""

from __future__ import annotations

import time
import uuid

import redis

from domain.errors import ServiceUnavailable

_ACQUIRE = """
local key = KEYS[1]
local ukey = KEYS[2]
local now = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local ulimit = tonumber(ARGV[4])
local token = ARGV[5]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now)
redis.call('ZREMRANGEBYSCORE', ukey, '-inf', now)
if redis.call('ZCARD', ukey) >= ulimit then return 0 end
if redis.call('ZCARD', key) >= limit then return 0 end
redis.call('ZADD', key, now + ttl, token)
redis.call('ZADD', ukey, now + ttl, token)
redis.call('EXPIRE', key, ttl * 2)
redis.call('EXPIRE', ukey, ttl * 2)
return 1
"""


class RedisRateLimiter:
    def __init__(self, client: redis.Redis) -> None:
        self.r = client

    def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        bucket = f"rl:{key}:{int(time.time() // window_seconds)}"
        try:
            pipe = self.r.pipeline()
            pipe.incr(bucket)
            pipe.expire(bucket, window_seconds + 5)
            count, _ = pipe.execute()
        except redis.RedisError as exc:  # fail closed: no unlimited login attempts
            raise ServiceUnavailable(code="rate_limiter_unavailable") from exc
        return int(count) <= limit


class RedisConcurrencyLimiter:
    def __init__(self, client: redis.Redis, *, name: str, limit: int, per_user_limit: int, lease_seconds: int) -> None:
        self.r = client
        self.key = f"sem:{name}"
        self.limit = limit
        self.per_user_limit = per_user_limit
        self.lease_seconds = lease_seconds
        self._acquire = self.r.register_script(_ACQUIRE)

    def acquire(self, holder: str, *, user_key: str, timeout_seconds: float) -> str | None:
        token = f"{holder}:{uuid.uuid4()}"
        deadline = time.monotonic() + timeout_seconds
        while True:
            try:
                ok = self._acquire(
                    keys=[self.key, f"{self.key}:u:{user_key}"],
                    args=[time.time(), self.lease_seconds, self.limit, self.per_user_limit, token],
                )
            except redis.RedisError as exc:
                raise ServiceUnavailable(code="concurrency_limiter_unavailable") from exc
            if ok:
                return token
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.5)

    def release(self, token: str, *, user_key: str) -> None:
        try:
            pipe = self.r.pipeline()
            pipe.zrem(self.key, token)
            pipe.zrem(f"{self.key}:u:{user_key}", token)
            pipe.execute()
        except redis.RedisError:
            pass  # lease expires on its own


def redis_client(url: str) -> redis.Redis:
    return redis.Redis.from_url(url, socket_timeout=5, socket_connect_timeout=5, health_check_interval=30)

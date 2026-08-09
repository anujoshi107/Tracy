# INC-102 — Authentication failures during Redis latency event

## Summary
Login success rate dropped while the Redis session store experienced sustained high latency.

## Evidence
Redis request latency exceeded the authentication timeout, session lookups failed, and JWT validation retries increased at the same timestamps.

## Root cause
Authentication depended on Redis-backed session data and failed when Redis latency exceeded request deadlines.

## Prevention
Added Redis latency alerts, dependency error-rate monitoring, and safer retry limits.

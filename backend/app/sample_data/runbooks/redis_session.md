# Redis Session Store Runbook

## Symptoms
Login failures, slow authentication, session lookup timeouts, token-validation retries, and elevated Redis latency.

## Likely cause
The authentication service can fail when its Redis-backed session store is unavailable or too slow to satisfy request deadlines.

## Diagnosis
1. Check Redis latency and connection-pool waiters.
2. Compare login error rate with Redis timeout events.
3. Confirm whether JWT failures are caused by missing session state rather than invalid credentials.

## Remediation
Restore Redis health or connectivity, reduce overloaded operations, and verify authentication latency after recovery.

## Prevention
Alert on Redis latency, connection saturation, and authentication dependency error rates. Review session TTL and retry behavior.

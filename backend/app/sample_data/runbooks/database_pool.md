# Database Connection Pool Runbook

## Symptoms
API timeout errors, HTTP 503 responses, zero available database connections, high pool waiters, and slow checkout or payment requests.

## Likely cause
The application has consumed all available database connections. Slow queries or leaked connections can keep connections checked out long enough to saturate the pool.

## Diagnosis
1. Inspect active and idle connection counts.
2. Check pool waiters and connection acquisition latency.
3. Identify long-running SQL queries.
4. Verify that application code releases connections after requests.

## Remediation
1. Stop or optimize long-running queries.
2. Restart only the affected service if connections are stuck and operational policy allows it.
3. Temporarily adjust pool capacity only after confirming database capacity.
4. Verify recovery through latency and error-rate metrics.

## Prevention
Alert before pool utilization reaches saturation, add connection-leak detection, tune timeouts, and continuously review slow-query performance.

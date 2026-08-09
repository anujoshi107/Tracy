# INC-101 — Payment API degradation from database pool exhaustion

## Summary
Payment checkout returned HTTP 503 for 17 minutes. The payment API exhausted its 100-connection database pool while several transaction queries ran much longer than normal.

## Evidence
Pool utilization reached 100/100, connection acquisition timed out, and checkout latency increased sharply. The incident recovered after the slow-query load was reduced and stuck application connections cleared.

## Root cause
Database connection pool exhaustion caused by long-running transaction queries combined with insufficient connection release under peak traffic.

## Prevention
Added pool-utilization alerts, slow-query review, and connection-leak instrumentation.

# Upstream Timeout Runbook

## Symptoms
API gateway 502 responses, upstream connection timeouts, high dependency latency, and an open circuit breaker.

## Likely cause
A downstream service is not responding within the gateway timeout, causing the gateway to fail requests and eventually open its circuit breaker.

## Diagnosis
Identify the failing upstream, compare its latency with gateway timeout settings, and inspect downstream saturation or errors.

## Remediation
Recover the downstream service first, then allow the circuit breaker to close after health checks succeed.

## Prevention
Monitor dependency latency, use sensible timeout budgets, and alert on circuit-breaker state changes.

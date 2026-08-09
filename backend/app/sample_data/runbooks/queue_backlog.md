# Queue Backlog Runbook

## Symptoms
Queue depth rises faster than jobs are processed, oldest-job age increases, and downstream latency is elevated.

## Likely cause
Worker capacity or downstream throughput is lower than the incoming job rate.

## Diagnosis
Compare enqueue rate with processing rate, inspect worker count, and identify slow downstream dependencies.

## Remediation
Recover the slow dependency, scale workers within safe limits, and prioritize old jobs according to operational policy.

## Prevention
Alert on queue depth and job age, autoscale on backlog signals, and capacity-test peak traffic.

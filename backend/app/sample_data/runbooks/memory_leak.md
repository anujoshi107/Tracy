# Worker Memory Growth Runbook

## Symptoms
A worker's resident memory rises continuously across jobs and eventually reaches the process or container memory limit.

## Likely cause
Objects, buffers, or caches are retained between jobs instead of being released, producing a memory leak or unbounded cache growth.

## Diagnosis
Compare memory after each batch, inspect heap profiles, and look for data structures whose size only increases.

## Remediation
Fix the retention path, cap caches, reduce batch size as a temporary mitigation, and verify memory returns to a stable baseline.

## Prevention
Track memory over time, add heap regression tests, and load-test representative batch volumes.

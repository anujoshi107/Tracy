# Kubernetes Memory / CrashLoopBackOff Runbook

## Symptoms
Container restarts, OOMKilled termination reason, exit code 137, memory usage near the configured limit, and CrashLoopBackOff.

## Likely cause
The workload exceeds its container memory limit or leaks memory until the kernel terminates it.

## Diagnosis
Inspect pod events, termination reason, restart count, memory working set, recent workload changes, and batch size.

## Remediation
Reduce the memory-intensive workload, correct leaks, or adjust resource limits after validating expected memory demand.

## Prevention
Add memory saturation alerts, load-test high-volume jobs, set realistic requests and limits, and investigate monotonic memory growth.

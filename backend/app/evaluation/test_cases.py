TEST_CASES = [
    {
        "id": "R01",
        "question": "Why is the payment API returning 503 after database timeouts?",
        "expected_sources": ["payment_api.log", "database_pool.md"],
    },
    {
        "id": "R02",
        "question": "What explains zero available database connections during checkout?",
        "expected_sources": ["payment_api.log", "database_pool.md"],
    },
    {
        "id": "R03",
        "question": "Checkout became slow while active DB connections reached the limit. What should we investigate?",
        "expected_sources": ["payment_api.log", "database_pool.md"],
    },
    {
        "id": "R04",
        "question": "Users cannot log in and Redis session-store latency is extremely high.",
        "expected_sources": ["auth_service.log", "redis_session.md"],
    },
    {
        "id": "R05",
        "question": "JWT validation failures increased at the same time as Redis timeouts.",
        "expected_sources": ["auth_service.log", "redis_session.md"],
    },
    {
        "id": "R06",
        "question": "Why is payment-worker repeatedly restarting with OOMKilled?",
        "expected_sources": ["kubernetes_payment_worker.log", "kubernetes_memory.md"],
    },
    {
        "id": "R07",
        "question": "A Kubernetes workload is in CrashLoopBackOff after memory usage hit its limit.",
        "expected_sources": ["kubernetes_payment_worker.log", "kubernetes_memory.md"],
    },
    {
        "id": "R08",
        "question": "The API gateway returns 502 because the inventory upstream is timing out.",
        "expected_sources": ["api_gateway.log", "upstream_timeout.md"],
    },
    {
        "id": "R09",
        "question": "Inventory requests are timing out and the gateway reports upstream connection failures.",
        "expected_sources": ["api_gateway.log", "upstream_timeout.md"],
    },
    {
        "id": "R10",
        "question": "Catalog worker memory keeps growing until the process is killed.",
        "expected_sources": ["catalog_worker.log", "memory_leak.md"],
    },
    {
        "id": "R11",
        "question": "The orders worker is delayed because the internal job queue keeps growing.",
        "expected_sources": ["order_worker.log", "queue_backlog.md"],
    },
    {
        "id": "R12",
        "question": "Have we seen a previous incident where database pool exhaustion caused payment failures?",
        "expected_sources": ["INC-101-database-pool.md"],
    },
    {
        "id": "R13",
        "question": "Find the historical auth outage caused by Redis session-store latency.",
        "expected_sources": ["INC-102-redis-auth.md"],
    },
    {
        "id": "R14",
        "question": "Why did the Kafka cluster lose its controller?",
        "expected_sources": [],
        "should_abstain": True,
    },
    {
        "id": "R15",
        "question": "Which TLS certificate expired on the public load balancer?",
        "expected_sources": [],
        "should_abstain": True,
    },
    {
        "id": "R16",
        "question": "Why did the DNS provider stop resolving our production domain?",
        "expected_sources": [],
        "should_abstain": True,
    },
    {
        "id": "R17",
        "question": "Which node ran out of disk space during the backup job?",
        "expected_sources": [],
        "should_abstain": True,
    },
    {
        "id": "R18",
        "question": "Why were authentication requests slow while session storage was degraded?",
        "expected_sources": ["auth_service.log", "redis_session.md"],
    },
]

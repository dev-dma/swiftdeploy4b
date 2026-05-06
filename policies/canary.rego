package canary

default allow := false

allow if {
    input.error_rate <= 0.01
    input.p99_latency_ms <= 500
    input.last_30s_requests > 0
}

reason := "Canary is healthy" if allow
reason := "High error rate or slow latency" if not allow

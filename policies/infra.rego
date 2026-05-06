package infra

default allow := false

allow if {
    input.disk_free_gb > 10
    input.cpu_load < 2.0
}

reason := "Disk free and CPU load OK" if allow
reason := "Not enough disk or high CPU" if not allow

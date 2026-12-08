from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone


def generate_synthetic_log(scenario: str, line_count: int, seed: int) -> tuple[str, list[int]]:
    random.seed(seed)
    if scenario == "hdfs_session":
        return _generate_hdfs(line_count)
    if scenario == "bgl_line":
        return _generate_bgl(line_count)
    if scenario == "cpu_memory_latency":
        return _generate_metrics(line_count)
    if scenario == "multi_service_root_cause":
        return _generate_multi_service_root_cause(line_count)
    if scenario == "response_time_outage":
        return _generate_response_time_outage(line_count)
    if scenario == "normal_spike_vs_real_anomaly":
        return _generate_normal_spike_vs_real_anomaly(line_count)
    if scenario == "normal_noise":
        return _generate_normal(line_count)
    return _generate_openstack(line_count)


def _base_time() -> datetime:
    return datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def _generate_openstack(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(12, line_count // 2)
    anomaly_lines = list(range(anomaly_start, anomaly_start + 5))
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 20)).isoformat().replace("+00:00", "Z")
        if idx == anomaly_start:
            line = f"{ts} compute-01 nova-api INFO req-77 request_received boot instance vm-944"
        elif idx == anomaly_start + 1:
            line = f"{ts} controller nova-scheduler WARNING req-77 scheduler_selected_host compute-01 retry=2"
        elif idx == anomaly_start + 2:
            line = f"{ts} compute-01 nova-compute ERROR req-77 libvirtError failed to spawn instance vm-944"
        elif idx == anomaly_start + 3:
            line = f"{ts} compute-01 rabbitmq ERROR req-77 rpc_timeout nova-compute did not respond"
        elif idx == anomaly_start + 4:
            line = f"{ts} compute-01 nova-compute CRITICAL req-77 instance_error vm-944 state=ERROR"
        else:
            host = f"compute-{(idx % 4) + 1:02d}"
            line = f"{ts} {host} nova-compute INFO req-{1000 + idx} heartbeat ok cpu={25 + idx % 9}"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_hdfs(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(14, line_count // 2)
    anomaly_lines = list(range(anomaly_start, anomaly_start + 4))
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 15)).isoformat().replace("+00:00", "Z")
        block = "blk_-900001" if anomaly_start <= idx <= anomaly_start + 3 else f"blk_{100000 + (idx % 40)}"
        if idx == anomaly_start:
            line = f"{ts} DataNode INFO {block} Receiving block from client"
        elif idx == anomaly_start + 1:
            line = f"{ts} DataNode WARNING {block} PacketResponder slow ack detected"
        elif idx == anomaly_start + 2:
            line = f"{ts} DataNode ERROR {block} ChecksumException while writing replica"
        elif idx == anomaly_start + 3:
            line = f"{ts} NameNode CRITICAL {block} Marking block corrupt after replica failure"
        else:
            line = f"{ts} DataNode INFO {block} Verification succeeded"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_bgl(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(17, line_count // 2)
    anomaly_lines = [anomaly_start, anomaly_start + 1, anomaly_start + 2]
    for idx in range(1, line_count + 1):
        ts = f"2005-06-03-15.{(idx // 60) % 60:02d}.{idx % 60:02d}.363779"
        node = f"R02-M1-N{idx % 4}-C:J{10 + idx % 5}-U{10 + idx % 7}"
        if idx == anomaly_start:
            line = f"{ts} {node} FATAL kernel panic machine check exception bank 4"
        elif idx == anomaly_start + 1:
            line = f"{ts} {node} ERROR fatal data storage interrupt detected"
        elif idx == anomaly_start + 2:
            line = f"{ts} {node} CRITICAL node card disabled after repeated parity faults"
        else:
            line = f"{ts} {node} INFO torus link status normal heartbeat={idx}"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_metrics(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(20, line_count // 2)
    anomaly_lines = list(range(anomaly_start, anomaly_start + 6))
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 30)).isoformat().replace("+00:00", "Z")
        if anomaly_start <= idx <= anomaly_start + 5:
            cpu = 93 + idx % 5
            mem = 91 + idx % 6
            latency = 1800 + idx * 3
            level = "ERROR" if idx % 2 == 0 else "WARNING"
            msg = "resource saturation before request failures"
        else:
            cpu = 30 + idx % 8
            mem = 42 + idx % 6
            latency = 120 + idx % 20
            level = "INFO"
            msg = "service metrics normal"
        lines.append(
            f"{ts} compute-02 nova-compute {level} req-metric-{idx} {msg} cpu={cpu} memory={mem} latency={latency}"
        )
    return "\n".join(lines), anomaly_lines


def _generate_multi_service_root_cause(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(50, line_count // 2)
    anomaly_lines = list(range(anomaly_start - 10, anomaly_start + 7))
    normal_spike_start = max(12, anomaly_start // 3)
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 20)).isoformat().replace("+00:00", "Z")
        if normal_spike_start <= idx <= normal_spike_start + 3:
            line = f"{ts} compute-03 nova-api INFO req-normal-{idx} normal spike expected burst duration={820 + idx} requests=bulk-read"
        elif anomaly_start - 10 <= idx <= anomaly_start - 6:
            step = idx - (anomaly_start - 10)
            cpu = 78 + step * 4
            mem = 76 + step * 5
            latency = 520 + step * 180
            line = (
                f"{ts} compute-01 nova-compute WARNING req-root-44 resource pressure building "
                f"cpu={cpu} memory={mem} latency={latency}"
            )
        elif idx == anomaly_start - 5:
            line = f"{ts} compute-01 nova-api WARNING req-root-44 response_time=1450 request backlog before outage"
        elif idx == anomaly_start - 4:
            line = f"{ts} controller nova-scheduler WARNING req-root-44 scheduler_selected_host compute-01 retry=3"
        elif idx == anomaly_start - 3:
            line = f"{ts} compute-01 nova-compute ERROR req-root-44 libvirtError failed to spawn instance vm-221"
        elif idx == anomaly_start - 2:
            line = f"{ts} compute-01 rabbitmq ERROR req-root-44 rpc_timeout nova-compute did not respond"
        elif idx == anomaly_start - 1:
            line = f"{ts} network-01 neutron-server ERROR req-root-44 port_binding_failed downstream compute timeout"
        elif idx == anomaly_start:
            line = f"{ts} compute-01 nova-compute CRITICAL req-root-44 instance_error vm-221 state=ERROR root_service=nova-compute"
        elif anomaly_start < idx <= anomaly_start + 6:
            line = f"{ts} compute-01 nova-compute ERROR req-root-44 repeated failure after outage response_time={1800 + idx}"
        else:
            host = f"compute-{(idx % 5) + 1:02d}"
            line = f"{ts} {host} nova-compute INFO req-{2000 + idx} heartbeat ok cpu={24 + idx % 11}"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_response_time_outage(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    anomaly_start = max(32, line_count // 2)
    anomaly_lines = list(range(anomaly_start - 4, anomaly_start + 4))
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 25)).isoformat().replace("+00:00", "Z")
        if anomaly_start - 4 <= idx < anomaly_start:
            line = f"{ts} api-gateway nova-api WARNING req-lat-{idx} response_time={950 + idx * 18} latency rising before outage"
        elif idx == anomaly_start:
            line = f"{ts} api-gateway nova-api ERROR req-lat-{idx} timeout outage response_time={1900 + idx}"
        elif anomaly_start < idx <= anomaly_start + 3:
            line = f"{ts} api-gateway nova-api CRITICAL req-lat-{idx} unavailable response_time={2200 + idx}"
        else:
            line = f"{ts} api-gateway nova-api INFO req-lat-{idx} request ok response_time={120 + idx % 18}"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_normal_spike_vs_real_anomaly(line_count: int) -> tuple[str, list[int]]:
    lines: list[str] = []
    benign_start = max(10, line_count // 4)
    anomaly_start = max(32, (line_count * 2) // 3)
    anomaly_lines = list(range(anomaly_start, anomaly_start + 5))
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 20)).isoformat().replace("+00:00", "Z")
        if benign_start <= idx <= benign_start + 4:
            line = f"{ts} compute-04 nova-api INFO req-benign-{idx} normal spike expected burst duration={900 + idx} autoscale healthy"
        elif idx == anomaly_start:
            line = f"{ts} compute-02 nova-api INFO req-real-55 request_received boot instance vm-501"
        elif idx == anomaly_start + 1:
            line = f"{ts} controller nova-scheduler WARNING req-real-55 scheduler_selected_host compute-02 retry=2"
        elif idx == anomaly_start + 2:
            line = f"{ts} compute-02 nova-compute ERROR req-real-55 libvirtError failed to spawn instance vm-501"
        elif idx == anomaly_start + 3:
            line = f"{ts} compute-02 rabbitmq ERROR req-real-55 rpc_timeout nova-compute did not respond"
        elif idx == anomaly_start + 4:
            line = f"{ts} compute-02 nova-compute CRITICAL req-real-55 instance_error vm-501 state=ERROR"
        else:
            host = f"compute-{(idx % 4) + 1:02d}"
            line = f"{ts} {host} nova-compute INFO req-{3000 + idx} heartbeat ok cpu={26 + idx % 10}"
        lines.append(line)
    return "\n".join(lines), anomaly_lines


def _generate_normal(line_count: int) -> tuple[str, list[int]]:
    lines = []
    for idx in range(1, line_count + 1):
        ts = (_base_time() + timedelta(seconds=idx * 30)).isoformat().replace("+00:00", "Z")
        lines.append(f"{ts} compute-{idx % 4:02d} nova-compute INFO req-{idx} normal heartbeat ok")
    return "\n".join(lines), []

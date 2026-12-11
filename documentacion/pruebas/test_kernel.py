#!/usr/bin/env python3
"""Pruebas de caja negra contra el binario C++."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Estructura: SO-Sim/so-simulator (código) y SO-Sim/documentacion/pruebas (este archivo)
CODE = Path(__file__).resolve().parent.parent.parent / "so-simulator"
BIN = CODE / "backend" / "build" / ("sosim.exe" if os.name == "nt" else "sosim")


def run(payload, timeout=60):
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.json"
        outp = Path(td) / "out.json"
        inp.write_text(json.dumps(payload), encoding="utf-8")
        r = subprocess.run([str(BIN), "-i", str(inp), "-o", str(outp)],
                           capture_output=True, text=True, timeout=timeout)
        assert r.returncode == 0, r.stderr
        return json.loads(outp.read_text(encoding="utf-8"))


def test_fcfs():
    data = run({
        "module": "schedule",
        "schedule": {
            "algorithm": "FCFS",
            "compare": False,
            "processes": [
                {"pid": 1, "name": "P1", "arrival": 0, "burst": 24, "priority": 1},
                {"pid": 2, "name": "P2", "arrival": 0, "burst": 3, "priority": 1},
                {"pid": 3, "name": "P3", "arrival": 0, "burst": 3, "priority": 1},
            ],
        },
    })["schedule"]
    by_pid = {p["pid"]: p for p in data["processes"]}
    assert by_pid[1]["waiting"] == 0
    assert by_pid[2]["waiting"] == 24
    assert by_pid[3]["waiting"] == 27
    assert abs(data["avg_waiting"] - 17.0) < 1e-6


def test_sjf():
    data = run({
        "module": "schedule",
        "schedule": {
            "algorithm": "SJF",
            "compare": False,
            "processes": [
                {"pid": 1, "name": "P1", "arrival": 0, "burst": 24, "priority": 1},
                {"pid": 2, "name": "P2", "arrival": 0, "burst": 3, "priority": 1},
                {"pid": 3, "name": "P3", "arrival": 0, "burst": 3, "priority": 1},
            ],
        },
    })["schedule"]
    by_pid = {p["pid"]: p for p in data["processes"]}
    assert by_pid[2]["waiting"] == 0
    assert by_pid[3]["waiting"] == 3
    assert by_pid[1]["waiting"] == 6
    assert abs(data["avg_waiting"] - 3.0) < 1e-6


def test_fifo_pages():
    refs = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
    data = run({
        "module": "memory",
        "memory": {
            "contiguous": {"total_memory": 32, "strategy": "FIRST_FIT", "requests": []},
            "paging": {"frames": 3, "compare": True, "references": refs},
        },
    })["memory"]["paging"]["results"]
    by_algo = {r["algorithm"]: r["page_faults"] for r in data}
    assert by_algo["FIFO"] == 15
    assert by_algo["LRU"] == 12
    assert by_algo["OPTIMAL"] == 9


def test_sync_invariants():
    data = run({
        "module": "sync",
        "sync": {
            "producers": 2, "consumers": 2, "buffer_size": 3,
            "items_per_producer": 4, "items_per_consumer": 4, "realtime": False,
        },
    })["sync"]
    inv = data["invariants"]
    assert inv["no_overflow"] is True
    assert inv["no_underflow"] is True
    assert inv["no_deadlock"] is True


def test_sync_realtime_balanced():
    data = run({
        "module": "sync",
        "sync": {
            "producers": 2, "consumers": 2, "buffer_size": 3,
            "items_per_producer": 5, "items_per_consumer": 5, "realtime": True,
        },
    })["sync"]
    inv = data["invariants"]
    assert inv["balanced_workload"] is True
    assert inv["workload_completed"] is True
    assert inv["produced"] == inv["consumed"] == 10
    assert inv["final_buffer"] == 0
    assert inv["no_overflow"] and inv["no_underflow"]


def test_sync_realtime_unbalanced_does_not_hang():
    """Regresión: antes los hilos quedaban esperando para siempre."""
    data = run({
        "module": "sync",
        "sync": {
            "producers": 2, "consumers": 1, "buffer_size": 2,
            "items_per_producer": 5, "items_per_consumer": 5, "realtime": True,
        },
    }, timeout=10)["sync"]
    inv = data["invariants"]
    assert inv["balanced_workload"] is False
    assert inv["no_deadlock"] is True
    assert inv["consumed"] == 5
    # Los productores pueden abortar en cuanto el único consumidor termina,
    # por lo que lo producido está entre 5 y 10 (nunca se cuelga).
    assert 5 <= inv["produced"] <= 10
    assert inv["final_buffer"] == inv["produced"] - inv["consumed"]


# ------------------------------------------------------------------ Módulo 1: fork/exec e hilos reales
def test_processes_fork_exec_and_threads():
    data = run({
        "module": "processes",
        "processes": {
            "workers": 3, "iterations": 2000, "fork_exec": True, "message": "SO-Sim demo",
        },
    })["processes"]
    assert data["implemented"] is True and data["status"] == "ok"

    fork = data["fork_exec"]
    if os.name != "nt":
        assert fork["enabled"] is True and fork["ok"] is True
        assert fork["output"] == "SO-Sim demo"
        assert fork["child_pid"] > 0 and fork["parent_pid"] != fork["child_pid"]

    threads = data["threads"]
    assert threads["expected"] == 3 * 2000
    assert threads["observed"] == threads["expected"]
    assert threads["mutex_protected"] is True
    assert len(data["process_tree"]) >= 4


# ------------------------------------------------------------------ SO integrado ("os")
REFS = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]


def run_os(os_cfg):
    return run({"module": "os", "os": os_cfg})["os"]


def test_os_fcfs_contiguous():
    d = run_os({
        "scheduler": {"algorithm": "FCFS"},
        "memory": {"mode": "contiguous", "total_memory": 100},
        "processes": [
            {"pid": 1, "name": "P1", "burst": 24, "mem_size": 10},
            {"pid": 2, "name": "P2", "burst": 3, "mem_size": 10},
            {"pid": 3, "name": "P3", "burst": 3, "mem_size": 10},
        ],
    })
    assert abs(d["metrics"]["avg_waiting"] - 17.0) < 1e-6
    assert d["deadlock"] is False


def test_os_page_faults_classic():
    got = {}
    for algo in ("FIFO", "LRU", "OPTIMAL"):
        d = run_os({
            "scheduler": {"algorithm": "FCFS"},
            "memory": {"mode": "paged", "frames": 3, "replacement": algo, "page_fault_penalty": 1},
            "processes": [{"pid": 1, "name": "P", "burst": 20, "pages": 8, "refs": REFS}],
        })
        got[algo] = d["memory"]["page_faults"]
    assert got == {"FIFO": 15, "LRU": 12, "OPTIMAL": 9}, got


def test_os_page_fault_blocks_process():
    d = run_os({
        "scheduler": {"algorithm": "FCFS"},
        "memory": {"mode": "paged", "frames": 2, "replacement": "FIFO", "page_fault_penalty": 4},
        "processes": [{"pid": 1, "name": "P", "burst": 3, "pages": 3, "refs": [0, 1, 2]}],
    })
    p = d["processes"][0]
    assert p["page_faults"] == 3
    assert p["blocked_pf"] == 3 * 3  # cada fallo bloquea (penalización - 1) ticks tras el trap
    assert p["turnaround"] == 3 + 3 * 4  # 3 ticks de CPU + 4 por fallo


def test_os_memory_wait_and_fragmentation():
    d = run_os({
        "scheduler": {"algorithm": "FCFS"},
        "memory": {"mode": "contiguous", "total_memory": 20, "strategy": "FIRST_FIT"},
        "processes": [
            {"pid": 1, "name": "A", "arrival": 0, "burst": 4, "mem_size": 12},
            {"pid": 2, "name": "B", "arrival": 1, "burst": 2, "mem_size": 12},
            {"pid": 3, "name": "C", "arrival": 0, "burst": 1, "mem_size": 50},
        ],
    })
    by = {p["pid"]: p for p in d["processes"]}
    assert by[3]["state"] == "REJECTED"
    assert by[2]["mem_wait"] > 0 and by[2]["state"] == "TERMINATED"


def test_os_sync_producer_consumer():
    d = run_os({
        "scheduler": {"algorithm": "RR", "quantum": 2},
        "memory": {"mode": "paged", "frames": 8, "replacement": "LRU", "page_fault_penalty": 1},
        "sync": {"buffer_size": 2},
        "processes": [
            {"pid": 1, "name": "Prod", "burst": 8, "role": "producer", "pages": 2},
            {"pid": 2, "name": "Cons", "burst": 8, "role": "consumer", "pages": 2},
        ],
    })
    s = d["sync"]
    assert s["produced"] == 8 and s["consumed"] == 8
    assert s["overflow"] == 0 and s["underflow"] == 0 and s["max_occupancy"] <= 2
    assert s["invariants_ok"] is True and d["deadlock"] is False
    for f in d["frames"]:
        assert 0 <= f["sync"]["buffer"] <= 2


def test_os_deadlock_detected():
    d = run_os({
        "scheduler": {"algorithm": "FCFS"},
        "memory": {"mode": "contiguous", "total_memory": 64},
        "sync": {"buffer_size": 2},
        "processes": [{"pid": 1, "name": "Cons", "burst": 3, "role": "consumer", "mem_size": 8}],
    })
    assert d["deadlock"] is True


def test_os_frames_never_exceed_capacity():
    d = run({"module": "os", "os": {
        "scheduler": {"algorithm": "RR", "quantum": 3},
        "memory": {"mode": "paged", "frames": 4, "replacement": "FIFO", "page_fault_penalty": 2},
        "processes": [{"pid": i, "name": f"P{i}", "arrival": i, "burst": 9, "pages": 6} for i in range(1, 5)],
    }})["os"]
    for f in d["frames"]:
        assert len(f["memory"]["frames"]) == 4
        used = [(m["pid"], m["page"]) for m in f["memory"]["frames"] if m["pid"] != -1]
        assert len(used) == len(set(used))  # ninguna página duplicada en RAM


def test_os_compare_present():
    d = run_os({
        "compare": True,
        "memory": {"mode": "paged", "frames": 3, "page_fault_penalty": 1},
        "processes": [{"pid": 1, "name": "P", "burst": 20, "pages": 8, "refs": REFS}],
    })
    assert [c["algorithm"] for c in d["comparison"]["schedulers"]] == ["FCFS", "SJF", "RR", "PRIORITY"]
    assert {c["algorithm"]: c["page_faults"] for c in d["comparison"]["replacement"]} == {
        "FIFO": 15, "LRU": 12, "OPTIMAL": 9}


def test_os_thrashing_still_terminates():
    """Más procesos que marcos: debe terminar (una página recién cargada no se expulsa antes de usarse)."""
    procs = [{"pid": i, "name": f"P{i}", "burst": 6, "pages": 3} for i in range(1, 8)]
    for frames in (1, 2, 3, 6):
        for rep in ("FIFO", "LRU", "OPTIMAL"):
            d = run_os({
                "scheduler": {"algorithm": "RR", "quantum": 2},
                "memory": {"mode": "paged", "frames": frames, "replacement": rep, "page_fault_penalty": 3},
                "processes": procs,
            })
            assert d["timeout"] is False and d["metrics"]["completed"] == 7, (frames, rep)



# ------------------------------------------------------------------ Módulo 4: E/S y Archivos
def test_io_modes_and_fs():
    d = run({
        "module": "io",
        "io": {
            "mode": "dma",
            "buffering": "double",
            "compare": True,
            "fs": {
                "allocation": "indexed",
                "total_blocks": 24,
                "files": [
                    {"name": "kernel.sys", "owner": "root", "permissions": "rwxr-x", "blocks": 4},
                    {"name": "notas.txt", "owner": "alumno", "permissions": "rw----", "blocks": 3},
                ],
                "operations": [
                    {"op": "read", "user": "alumno", "file": "notas.txt"},
                    {"op": "read", "user": "invitado", "file": "notas.txt"},
                    {"op": "write", "user": "alumno", "file": "kernel.sys"},
                ],
            },
        },
    })["io"]
    assert d["implemented"] is True and d["status"] == "ok"
    by_mode = {c["mode"]: c for c in d["comparison"]}
    assert by_mode["polling"]["cpu_ticks_used"] > by_mode["interrupt"]["cpu_ticks_used"]
    assert by_mode["interrupt"]["cpu_ticks_used"] > by_mode["dma"]["cpu_ticks_used"]
    assert by_mode["dma"]["interrupts"] == 3  # 1 IRQ por dispositivo

    fs = d["filesystem"]
    assert fs["allocation"] == "indexed"
    assert fs["used_blocks"] == (1 + 4) + (1 + 3)  # bloques de datos + 1 bloque índice por archivo
    ops = {(o["op"], o["user"], o["file"]): o["allowed"] for o in fs["operations_log"]}
    assert ops[("READ", "alumno", "notas.txt")] is True
    assert ops[("READ", "invitado", "notas.txt")] is False
    assert ops[("WRITE", "alumno", "kernel.sys")] is False


# ------------------------------------------------------------------ Módulo 5: Seguridad
def test_security_auth_acl_crypto():
    for cipher in ("xor", "aes-demo", "rsa-demo"):
        d = run({
            "module": "security",
            "security": {
                "cipher": cipher,
                "plaintext": "SEMAFORO_MUTEX_1",
                "key": "ClaveSecreta",
            },
        })["security"]
        assert d["implemented"] is True
        assert d["encryption"]["integrity_verified"] is True
        assert d["encryption"]["decrypted"] == "SEMAFORO_MUTEX_1"
        file_demo = d["encryption"]["file_demo"]
        assert file_demo["written"] is True and file_demo["read"] is True
        assert file_demo["decrypted_matches"] is True
        assert file_demo["removed"] is True and file_demo["ok"] is True
        assert d["metrics"]["auth_success"] >= 2
        assert d["metrics"]["access_denied"] >= 1


# ------------------------------------------------------------------ Módulo 6: Distribuidos
def test_distributed_lamport_and_rpc():
    d = run({
        "module": "distributed",
        "distributed": {
            "protocol": "rpc",
            "nodes": [
                {"id": 0, "name": "Nodo-0", "status": "online", "latency": 2},
                {"id": 1, "name": "Nodo-1", "status": "online", "latency": 3},
                {"id": 2, "name": "Nodo-2", "status": "failed", "latency": 2},
            ],
            "messages": [
                {"from": 0, "to": 1, "protocol": "rpc", "payload": "alloc_frame(5)"},
                {"from": 0, "to": 2, "protocol": "rpc", "payload": "sync_replica()"},
            ],
        },
    })["distributed"]
    assert d["implemented"] is True
    assert d["leader_id"] == 1  # Nodo-2 está caído, líder Bully es Nodo-1
    assert d["metrics"]["rpcs_completed"] == 1
    assert d["metrics"]["dropped_packets"] == 1
    for ev in d["timeline"]:
        if ev["status"] == "DELIVERED":
            assert ev["lamport_recv"] > ev["lamport_send"]


# ------------------------------------------------------------------ Unión completa ("all" + "os")
def test_all_modules_integrated():
    demo_all = json.loads((CODE.parent / "documentacion" / "ejemplos" / "demo_all.json").read_text(encoding="utf-8"))
    out = run(demo_all)
    for mod in ("processes", "schedule", "sync", "memory", "io", "security", "distributed"):
        assert mod in out, f"Falta {mod} en module=all"

    demo_os_full = json.loads((CODE.parent / "documentacion" / "ejemplos" / "demo_os_completo.json").read_text(encoding="utf-8"))
    os_out = run(demo_os_full)["os"]
    by_name = {p["name"]: p for p in os_out["processes"]}
    assert by_name["KernelInit"]["state"] == "TERMINATED"
    assert by_name["KernelInit"]["io_ops"] >= 1
    assert by_name["KernelInit"]["rpc_ops"] >= 1
    assert by_name["Intruso"]["state"] == "SEC_DENIED"
    assert os_out["io"]["enabled"] is True
    assert os_out["security"]["denied"] == 1
    assert os_out["distributed"]["messages_sent"] >= 2

def main():
    if not BIN.exists():
        print("Compila primero el núcleo.", file=sys.stderr)
        return 1
    test_fcfs()
    test_sjf()
    test_fifo_pages()
    test_sync_invariants()
    test_sync_realtime_balanced()
    test_sync_realtime_unbalanced_does_not_hang()
    test_processes_fork_exec_and_threads()
    test_io_modes_and_fs()
    test_security_auth_acl_crypto()
    test_distributed_lamport_and_rpc()
    test_all_modules_integrated()
    for name, fn in sorted(globals().items()):
        if name.startswith("test_os_") and callable(fn):
            fn()
    print("OK: todos los módulos 1-6 + SO integrado (planificación, memoria, sincronización, E/S, seguridad, distribuidos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

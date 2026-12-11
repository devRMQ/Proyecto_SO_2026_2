"""Laboratorio 1B: creación real de procesos (fork/exec) e hilos (std::thread)."""
from __future__ import annotations

from typing import Any, Dict

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from engine import run_kernel


class ProcessesTab(QWidget):
    def __init__(self, notify, parent=None):
        super().__init__(parent)
        self.notify = notify
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        self.workers = QSpinBox(); self.workers.setRange(1, 32); self.workers.setValue(4)
        self.iterations = QSpinBox(); self.iterations.setRange(100, 200000); self.iterations.setValue(20000)
        self.fork = QCheckBox("Ejecutar fork/exec real"); self.fork.setChecked(True)
        self.message = QLineEdit("SO-Sim fork/exec OK")
        btn = QPushButton("Demostrar procesos e hilos")
        btn.clicked.connect(self.run)

        for w, label in [
            (self.workers, "Hilos"),
            (self.iterations, "Iteraciones/hilo"),
            (self.message, "Mensaje del hijo"),
        ]:
            box = QVBoxLayout()
            box.addWidget(QLabel(label))
            box.addWidget(w)
            row.addLayout(box)
        row.addWidget(self.fork)
        row.addStretch()
        row.addWidget(btn)
        layout.addLayout(row)

        mid = QHBoxLayout()
        self.tree = QTableWidget(0, 5)
        self.tree.setHorizontalHeaderLabels(["PID", "Nombre", "Padre", "Hijos", "Profundidad"])
        self.tree.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        mid.addWidget(self.tree, 2)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        mid.addWidget(self.log, 3)
        layout.addLayout(mid)

        hint = QLabel(
            "Módulo 1: el núcleo crea un proceso hijo real con fork()+execl()/waitpid() "
            "(o el fallback de Windows) y ejecuta hilos reales con std::thread y std::mutex. "
            "El contador observado debe coincidir con hilos × iteraciones."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def run(self):
        payload = {
            "module": "processes",
            "processes": {
                "workers": self.workers.value(),
                "iterations": self.iterations.value(),
                "fork_exec": self.fork.isChecked(),
                "message": self.message.text() or "SO-Sim fork/exec OK",
                "processes": [
                    {"pid": 1, "name": "Init", "parent_pid": -1},
                    {"pid": 2, "name": "Shell", "parent_pid": 1},
                    {"pid": 3, "name": "Editor", "parent_pid": 2},
                    {"pid": 4, "name": "Compiler", "parent_pid": 2},
                ],
            },
        }
        try:
            data = run_kernel(payload, module="processes")
        except Exception as exc:  # noqa: BLE001
            self.notify(str(exc), error=True)
            return

        proc = data.get("processes", {})
        tree = proc.get("process_tree", [])
        self.tree.setRowCount(len(tree))
        for i, n in enumerate(tree):
            vals = [n.get("pid"), n.get("name"), n.get("parent_pid"),
                    ", ".join(str(c) for c in n.get("children", [])), n.get("depth")]
            for c, v in enumerate(vals):
                self.tree.setItem(i, c, QTableWidgetItem(str(v)))

        fork = proc.get("fork_exec", {})
        th = proc.get("threads", {})
        lines = [
            "== fork / exec ==",
            f"Mecanismo: {fork.get('mechanism', '—')}",
            f"Padre PID: {fork.get('parent_pid', '—')} · Hijo PID: {fork.get('child_pid', '—')}",
            f"Salida del hijo: {fork.get('output', '—')}",
            f"Exit code: {fork.get('exit_code', '—')} · ok={fork.get('ok')}",
            "",
            "== hilos ==",
            f"Hilos: {th.get('workers')} · iteraciones: {th.get('iterations')}",
            f"Esperado: {th.get('expected')} · observado: {th.get('observed')} · ok={th.get('ok')}",
            f"Mutex: {th.get('mutex_protected')} · tiempo: {th.get('elapsed_us')} µs",
            "",
            "== eventos ==",
        ]
        for e in proc.get("events", []):
            lines.append(f"- {e.get('event')}: {e.get('detail')}")
        self.log.setPlainText("\n".join(lines))
        self.notify("Demostración de fork/exec e hilos completada.")

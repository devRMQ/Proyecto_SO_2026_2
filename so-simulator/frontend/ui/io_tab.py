from __future__ import annotations

from typing import Any, Dict

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from engine import run_kernel
from ui.charts import BarCanvas


class IoTab(QWidget):
    def __init__(self, notify, parent=None):
        super().__init__(parent)
        self.notify = notify
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItems(["dma", "interrupt", "polling"])
        self.buffering = QComboBox()
        self.buffering.addItems(["double", "single", "none"])
        self.alloc = QComboBox()
        self.alloc.addItems(["indexed", "linked", "contiguous"])
        self.blocks = QSpinBox()
        self.blocks.setRange(8, 128)
        self.blocks.setValue(32)

        btn = QPushButton("Simular E/S y Archivos")
        btn.clicked.connect(self.run)

        for w, label in [
            (self.mode, "Modo E/S"),
            (self.buffering, "Buffering"),
            (self.alloc, "Asignación FS"),
            (self.blocks, "Bloques disco"),
        ]:
            box = QVBoxLayout()
            box.addWidget(QLabel(label))
            box.addWidget(w)
            row.addLayout(box)
        row.addStretch()
        row.addWidget(btn)
        layout.addLayout(row)

        self.chart = BarCanvas()
        layout.addWidget(self.chart)

        bottom = QHBoxLayout()
        self.files_table = QTableWidget(0, 5)
        self.files_table.setHorizontalHeaderLabels(["Archivo", "Dueño", "Permisos", "Bloques", "Índices / Mapa"])
        self.files_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        bottom.addWidget(self.files_table, 2)

        self.ops_table = QTableWidget(0, 5)
        self.ops_table.setHorizontalHeaderLabels(["Op", "Usuario", "Archivo", "Estado", "Detalle"])
        self.ops_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        bottom.addWidget(self.ops_table, 2)
        layout.addLayout(bottom)

        hint = QLabel(
            "Módulo 4: comparación de E/S (polling, interrupciones, DMA), buffering y sistema de archivos "
            "(asignación contigua, enlazada e indexada con permisos rwx)."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def run(self):
        payload = {
            "module": "io",
            "io": {
                "mode": self.mode.currentText(),
                "buffering": self.buffering.currentText(),
                "compare": True,
                "fs": {
                    "allocation": self.alloc.currentText(),
                    "total_blocks": self.blocks.value(),
                },
            },
        }
        try:
            data = run_kernel(payload, module="io")
        except Exception as exc:
            self.notify(str(exc), error=True)
            return

        io_res = data.get("io", {})
        cmp = io_res.get("comparison", [])
        if cmp:
            labels = [c.get("mode", "").upper() for c in cmp]
            series = {
                "Ticks totales": [c.get("total_ticks", 0) for c in cmp],
                "Ticks CPU": [c.get("cpu_ticks_used", 0) for c in cmp],
                "Interrupciones": [c.get("interrupts", 0) for c in cmp],
            }
            self.chart.plot_grouped(labels, series, "Comparación E/S: Polling vs Interrupt vs DMA", "ticks / IRQ")

        fs = io_res.get("filesystem", {})
        files = fs.get("files", [])
        self.files_table.setRowCount(len(files))
        for i, f in enumerate(files):
            vals = [
                f.get("name"),
                f.get("owner"),
                f.get("permissions"),
                f.get("size_blocks"),
                str(f.get("blocks")),
            ]
            for c, v in enumerate(vals):
                self.files_table.setItem(i, c, QTableWidgetItem(str(v)))

        ops = fs.get("operations_log", [])
        self.ops_table.setRowCount(len(ops))
        for i, op in enumerate(ops):
            vals = [
                op.get("op"),
                op.get("user"),
                op.get("file"),
                "ALLOWED" if op.get("allowed") else "DENIED",
                op.get("reason"),
            ]
            for c, v in enumerate(vals):
                self.ops_table.setItem(i, c, QTableWidgetItem(str(v)))

        self.notify("Simulación de E/S y sistema de archivos completada.")

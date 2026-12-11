from __future__ import annotations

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


class DistributedTab(QWidget):
    def __init__(self, notify, parent=None):
        super().__init__(parent)
        self.notify = notify
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        self.nodes = QSpinBox()
        self.nodes.setRange(2, 12)
        self.nodes.setValue(4)
        self.protocol = QComboBox()
        self.protocol.addItems(["rpc", "message"])
        btn = QPushButton("Simular clúster distribuido")
        btn.clicked.connect(self.run)

        for w, label in [
            (self.nodes, "Nodos"),
            (self.protocol, "Protocolo"),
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
        self.nodes_table = QTableWidget(0, 6)
        self.nodes_table.setHorizontalHeaderLabels(["ID", "Nodo", "Estado", "Líder", "Reloj Lamport", "Env/Rec"])
        self.nodes_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        bottom.addWidget(self.nodes_table, 2)

        self.msg_table = QTableWidget(0, 6)
        self.msg_table.setHorizontalHeaderLabels(["Paso", "Origen→Destino", "Tipo", "Payload", "Lamport", "Estado"])
        self.msg_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        bottom.addWidget(self.msg_table, 3)
        layout.addLayout(bottom)

        hint = QLabel(
            "Módulo 6: paso de mensajes y RPC entre nodos con relojes lógicos de Lamport y elección de coordinador Bully."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def run(self):
        payload = {
            "module": "distributed",
            "distributed": {
                "nodes": self.nodes.value(),
                "protocol": self.protocol.currentText(),
            },
        }
        try:
            data = run_kernel(payload, module="distributed")
        except Exception as exc:
            self.notify(str(exc), error=True)
            return

        dist = data.get("distributed", {})
        nodes = dist.get("nodes", [])
        self.nodes_table.setRowCount(len(nodes))
        for i, n in enumerate(nodes):
            vals = [
                n.get("id"),
                n.get("name"),
                n.get("status"),
                "SÍ" if n.get("is_leader") else "no",
                n.get("lamport_clock"),
                f"{n.get('sent')}/{n.get('received')}",
            ]
            for c, v in enumerate(vals):
                self.nodes_table.setItem(i, c, QTableWidgetItem(str(v)))

        if nodes:
            labels = [n.get("name", f"N{i}") for i, n in enumerate(nodes)]
            series = {
                "Reloj Lamport": [n.get("lamport_clock", 0) for n in nodes],
                "Enviados": [n.get("sent", 0) for n in nodes],
                "Recibidos": [n.get("received", 0) for n in nodes],
            }
            self.chart.plot_grouped(labels, series, "Relojes lógicos de Lamport y tráfico por nodo", "eventos")

        tl = dist.get("timeline", [])
        self.msg_table.setRowCount(len(tl))
        for i, e in enumerate(tl):
            vals = [
                e.get("step"),
                f"Nodo-{e.get('from')} → Nodo-{e.get('to')}",
                e.get("type"),
                e.get("payload"),
                f"{e.get('lamport_send')} → {e.get('lamport_recv')}",
                e.get("status"),
            ]
            for c, v in enumerate(vals):
                self.msg_table.setItem(i, c, QTableWidgetItem(str(v)))

        self.notify(f"Simulación distribuida completada (Líder: Nodo-{dist.get('leader_id')}).")

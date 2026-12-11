"""Análisis comparativo de los módulos 4, 5 y 6 (E/S, seguridad y distribuidos)."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from engine import run_kernel
from ui.charts import BarCanvas


class AnalysisExtraTab(QWidget):
    def __init__(self, notify, parent=None):
        super().__init__(parent)
        self.notify = notify
        self.data: Dict[str, Any] = {}

        root = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.io_mode = QComboBox(); self.io_mode.addItems(["dma", "interrupt", "polling"])
        self.buffering = QComboBox(); self.buffering.addItems(["double", "single", "none"])
        self.alloc = QComboBox(); self.alloc.addItems(["indexed", "linked", "contiguous"])
        self.cipher = QComboBox(); self.cipher.addItems(["aes-demo", "xor", "rsa-demo"])
        self.nodes = QSpinBox(); self.nodes.setRange(2, 12); self.nodes.setValue(4)
        self.protocol = QComboBox(); self.protocol.addItems(["rpc", "message"])
        run = QPushButton("Comparar Módulos 4–6")
        run.clicked.connect(self.run)
        exp = QPushButton("Exportar reporte (.md)")
        exp.clicked.connect(self.export)
        for w, label in [
            (self.io_mode, "Modo E/S"),
            (self.buffering, "Buffering"),
            (self.alloc, "Asignación FS"),
            (self.cipher, "Cifrado"),
            (self.nodes, "Nodos"),
            (self.protocol, "Protocolo"),
        ]:
            box = QVBoxLayout(); box.addWidget(QLabel(label)); box.addWidget(w)
            controls.addLayout(box)
        controls.addStretch()
        controls.addWidget(run)
        controls.addWidget(exp)
        root.addLayout(controls)

        grid = QGridLayout()
        self.c_io = BarCanvas()
        self.c_sec = BarCanvas()
        self.c_dist = BarCanvas()
        grid.addWidget(self.c_io, 0, 0)
        grid.addWidget(self.c_sec, 0, 1)
        grid.addWidget(self.c_dist, 1, 0, 1, 2)
        root.addLayout(grid, 3)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setStyleSheet("font-family: Menlo, Consolas, monospace;")
        root.addWidget(self.text, 2)

        hint = QLabel(
            "Módulo 4: polling vs interrupciones vs DMA y sistema de archivos. "
            "Módulo 5: autenticación, ACL y cifrado/descifrado de un archivo temporal. "
            "Módulo 6: RPC/paso de mensajes, relojes de Lamport y tolerancia a fallos. "
            "Usa el botón para ejecutar los tres módulos y exportar un reporte."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

    def run(self):
        try:
            io_payload = {
                "module": "io",
                "io": {
                    "mode": self.io_mode.currentText(),
                    "buffering": self.buffering.currentText(),
                    "compare": True,
                    "fs": {"allocation": self.alloc.currentText(), "total_blocks": 32},
                },
            }
            sec_payload = {
                "module": "security",
                "security": {
                    "cipher": self.cipher.currentText(),
                    "plaintext": "PCB_TOKEN_PID_42",
                    "key": "UNI-FIIS-SO",
                },
            }
            dist_payload = {
                "module": "distributed",
                "distributed": {
                    "nodes": self.nodes.value(),
                    "protocol": self.protocol.currentText(),
                    "retries": 1,
                },
            }
            sync_payload = {
                "module": "sync",
                "sync": {"producers": 2, "consumers": 2, "buffer_size": 4,
                         "items_per_producer": 8, "items_per_consumer": 8, "realtime": False},
            }
            self.data = {
                "io": run_kernel(io_payload, "io")["io"],
                "security": run_kernel(sec_payload, "security")["security"],
                "distributed": run_kernel(dist_payload, "distributed")["distributed"],
                "sync": run_kernel(sync_payload, "sync")["sync"],
            }
        except Exception as exc:  # noqa: BLE001
            self.notify(str(exc), True)
            return

        io_cmp = self.data["io"].get("comparison", [])
        if io_cmp:
            self.c_io.plot_grouped(
                [c["mode"].upper() for c in io_cmp],
                {"Ticks CPU": [c["cpu_ticks_used"] for c in io_cmp],
                 "Interrupciones": [c["interrupts"] for c in io_cmp]},
                "E/S: costo de CPU e interrupciones", "ticks / IRQ")

        sec = self.data["security"].get("metrics", {})
        self.c_sec.plot_grouped(
            ["Autenticación", "Control de acceso"],
            {"Permitido": [sec.get("auth_success", 0), sec.get("access_allowed", 0)],
             "Denegado/fallido": [sec.get("auth_failed", 0), sec.get("access_denied", 0)]},
            "Seguridad: autenticación y ACL", "eventos")

        dist = self.data["distributed"].get("metrics", {})
        self.c_dist.plot_grouped(
            ["Paquetes", "RPC", "Latencia media"],
            {"Valor": [dist.get("delivered_packets", 0), dist.get("rpcs_completed", 0),
                       dist.get("avg_latency", 0)]},
            "Distribuidos: entrega, RPC y latencia", "paquetes / ticks")

        self.text.setPlainText(self._report_text())
        self.notify("Análisis de los Módulos 4–6 completado.")

    def _report_text(self) -> str:
        io = self.data["io"]
        sec = self.data["security"]
        dist = self.data["distributed"]
        sync = self.data["sync"]
        lines = ["CONCLUSIONES MÓDULOS 4–6", ""]
        lines.append("Módulo 4 — E/S y archivos")
        lines.append(f"- Modo activo: {io.get('io_transfer', {}).get('mode')}")
        for c in io.get("comparison", []):
            lines.append(f"  · {c['mode']}: CPU={c['cpu_ticks_used']} ticks, "
                         f"IRQ={c['interrupts']}, overhead={c['cpu_overhead_pct']:.1f}%")
        fs = io.get("filesystem", {})
        lines.append(f"- FS {fs.get('allocation')}: {fs.get('used_blocks')}/{fs.get('total_blocks')} bloques usados, "
                     f"fragmentación externa={fs.get('external_fragmentation_events')} eventos")

        lines.append("")
        lines.append("Módulo 5 — Seguridad")
        enc = sec.get("encryption", {})
        fd = enc.get("file_demo", {})
        lines.append(f"- Cifrado: {enc.get('algorithm')} · integridad={enc.get('integrity_verified')}")
        lines.append(f"- Archivo: escrito={fd.get('written')}, leído={fd.get('read')}, "
                     f"descifrado={fd.get('decrypted_matches')}, eliminado={fd.get('removed')}")
        lines.append(f"- Métricas: auth_ok={sec.get('metrics', {}).get('auth_success')}, "
                     f"auth_fail={sec.get('metrics', {}).get('auth_failed')}, "
                     f"ACL_ok={sec.get('metrics', {}).get('access_allowed')}, "
                     f"ACL_deny={sec.get('metrics', {}).get('access_denied')}")

        lines.append("")
        lines.append("Módulo 6 — Distribuidos")
        lines.append(f"- Protocolo: {dist.get('protocol')} · líder={dist.get('leader_id')}")
        lines.append(f"- Entregados={dist.get('metrics', {}).get('delivered_packets')}, "
                     f"descartados={dist.get('metrics', {}).get('dropped_packets')}, "
                     f"RPC={dist.get('metrics', {}).get('rpcs_completed')}, "
                     f"latencia media={dist.get('metrics', {}).get('avg_latency'):.2f}")
        for n in dist.get("nodes", []):
            lines.append(f"  · Nodo {n['id']}: {n['status']}, líder={n['is_leader']}, "
                         f"Lamport={n['lamport_clock']}, env/rec={n['sent']}/{n['received']}")

        lines.append("")
        lines.append("Módulo 2 — Sincronización (verificación adicional)")
        inv = sync.get("invariants", {})
        lines.append(f"- {', '.join(f'{k}={v}' for k, v in inv.items())}")
        return "\n".join(lines)

    def export(self):
        if not self.data:
            self.notify("Primero ejecuta el análisis.", True)
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar reporte", "reporte_modulos_4_6.md",
                                               "Markdown (*.md)")
        if not path:
            return
        io = self.data["io"]
        sec = self.data["security"]
        dist = self.data["distributed"]
        md = [f"# Reporte SO-Sim — Módulos 4–6 ({datetime.now():%Y-%m-%d %H:%M})", "",
              "## E/S y archivos", "",
              "| Modo | Ticks totales | Ticks CPU | IRQ | Throughput |", "|---|---|---|---|---|"]
        for c in io.get("comparison", []):
            md.append(f"| {c['mode']} | {c['total_ticks']} | {c['cpu_ticks_used']} | "
                      f"{c['interrupts']} | {c['throughput_bps']:.2f} |")
        md += ["", "## Seguridad", "",
               f"- Cifrado: {sec.get('encryption', {}).get('algorithm')}",
               f"- Integridad: {sec.get('encryption', {}).get('integrity_verified')}",
               f"- Archivo: {json.dumps(sec.get('encryption', {}).get('file_demo', {}), ensure_ascii=False)}",
               "", "## Distribuidos", "",
               "| Nodo | Estado | Líder | Lamport | Enviados | Recibidos |",
               "|---|---|---|---|---|---|"]
        for n in dist.get("nodes", []):
            md.append(f"| {n['id']} | {n['status']} | {n['is_leader']} | {n['lamport_clock']} | "
                      f"{n['sent']} | {n['received']} |")
        md += ["", "## Conclusiones", "", "```", self._report_text(), "```", ""]
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(md))
        self.notify(f"Reporte guardado en {path}")

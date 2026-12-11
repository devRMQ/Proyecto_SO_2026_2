#!/usr/bin/env python3
"""Pruebas de integración de la GUI (PySide6) en modo offscreen.

Verifica que la pestaña «SO integrado» conserva los campos de los módulos 4-6
al cargar un escenario y al construir el payload, y que el núcleo los ejecuta.
Requiere PySide6 y matplotlib; si no están instalados, se omite con aviso.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND = ROOT / "so-simulator" / "frontend"
sys.path.insert(0, str(FRONTEND))

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    print("OMITIDO: PySide6 no está instalado. Instala frontend/requirements.txt.")
    raise SystemExit(0)

from ui.main_window import MainWindow  # noqa: E402


def test_tabs_present():
    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    names = [win.centralWidget().tabText(i) for i in range(win.centralWidget().count())]
    for expected in ("SO integrado", "Análisis 1–3", "Análisis 4–6",
                     "Lab 1A: Planificación", "Lab 1B: Procesos e hilos",
                     "Lab 2: Sincronización", "Lab 3: Memoria",
                     "Lab 4: E/S y Archivos", "Lab 5: Seguridad", "Lab 6: Distribuidos"):
        assert expected in names, f"Falta la pestaña {expected}: {names}"
    return app, win


def test_payload_keeps_modules_4_to_6(app, win):
    demo = json.loads((ROOT / "documentacion" / "ejemplos" / "demo_os_completo.json")
                      .read_text(encoding="utf-8"))
    win.os_tab.apply_scenario(demo["os"])
    payload = win.os_tab.build_payload()["os"]

    for key in ("scheduler", "memory", "sync", "io", "security", "distributed", "processes"):
        assert key in payload, f"El payload perdió la sección {key}"

    first = payload["processes"][0]
    for field in ("owner", "resource", "access_op", "io_every", "io_duration",
                  "io_device", "remote_node", "remote_op"):
        assert field in first, f"El proceso perdió el campo {field}"

    assert payload["io"]["mode"] in ("dma", "interrupt", "polling")
    assert isinstance(payload["security"]["acl"], list) and payload["security"]["acl"]
    assert payload["distributed"]["nodes"] >= 2


def test_integrated_run_exposes_4_to_6(win):
    win.os_tab.simulate()
    result = win.os_tab.result
    assert result and "frames" in result and result["frames"]
    for key in ("io", "security", "distributed"):
        assert key in result and result[key]["enabled"] is True, f"{key} no se ejecutó"
    text = win.os_tab.summary.text()
    assert "E/S" in text and "ACL" in text and "distribuido" in text


def main():
    app, win = test_tabs_present()
    test_payload_keeps_modules_4_to_6(app, win)
    test_integrated_run_exposes_4_to_6(win)
    print("OK: GUI integrada — pestañas, payload completo y ejecución de módulos 1-6")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

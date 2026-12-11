from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QStatusBar, QTabWidget

from ui.analysis_extra_tab import AnalysisExtraTab
from ui.analysis_tab import AnalysisTab
from ui.distributed_tab import DistributedTab
from ui.io_tab import IoTab
from ui.memory_tab import MemoryTab
from ui.os_tab import OsTab
from ui.processes_tab import ProcessesTab
from ui.schedule_tab import ScheduleTab
from ui.security_tab import SecurityTab
from ui.styles import STYLESHEET
from ui.sync_tab import SyncTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SO-Sim — Simulador completo de Sistema Operativo (Módulos 1 al 6)")
        self.resize(1340, 840)
        self.setStyleSheet(STYLESHEET)

        tabs = QTabWidget()
        self.os_tab = OsTab(self.notify)
        tabs.addTab(self.os_tab, "SO integrado")
        tabs.addTab(AnalysisTab(self.notify, self.os_tab.build_payload), "Análisis 1–3")
        tabs.addTab(AnalysisExtraTab(self.notify), "Análisis 4–6")
        tabs.addTab(ScheduleTab(self.notify), "Lab 1A: Planificación")
        tabs.addTab(ProcessesTab(self.notify), "Lab 1B: Procesos e hilos")
        tabs.addTab(SyncTab(self.notify), "Lab 2: Sincronización")
        tabs.addTab(MemoryTab(self.notify), "Lab 3: Memoria")
        tabs.addTab(IoTab(self.notify), "Lab 4: E/S y Archivos")
        tabs.addTab(SecurityTab(self.notify), "Lab 5: Seguridad")
        tabs.addTab(DistributedTab(self.notify), "Lab 6: Distribuidos")
        self.setCentralWidget(tabs)

        bar = QStatusBar()
        bar.addWidget(QLabel("Núcleo C++17 (sosim) Módulos 1–6 + GUI Python · JSON en shared_data/"))
        self.setStatusBar(bar)

    def notify(self, message: str, error: bool = False):
        if error:
            QMessageBox.critical(self, "Error", message)
        self.statusBar().showMessage(message, 8000)

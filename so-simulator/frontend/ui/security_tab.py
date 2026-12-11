from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from engine import run_kernel


class SecurityTab(QWidget):
    def __init__(self, notify, parent=None):
        super().__init__(parent)
        self.notify = notify
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        self.cipher = QComboBox()
        self.cipher.addItems(["aes-demo", "xor", "rsa-demo"])
        self.plaintext = QLineEdit("PCB_TOKEN_PID_42")
        self.key = QLineEdit("UNI-FIIS-SO")
        btn = QPushButton("Simular seguridad y cifrado")
        btn.clicked.connect(self.run)

        for w, label in [
            (self.cipher, "Algoritmo de cifrado"),
            (self.plaintext, "Mensaje / Token"),
            (self.key, "Clave simétrica"),
        ]:
            box = QVBoxLayout()
            box.addWidget(QLabel(label))
            box.addWidget(w)
            row.addLayout(box)
        row.addStretch()
        row.addWidget(btn)
        layout.addLayout(row)

        mid = QHBoxLayout()
        self.auth_table = QTableWidget(0, 4)
        self.auth_table.setHorizontalHeaderLabels(["Usuario", "Estado", "Token / Fallos", "Detalle"])
        self.auth_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        mid.addWidget(self.auth_table, 2)

        self.acl_table = QTableWidget(0, 5)
        self.acl_table.setHorizontalHeaderLabels(["Usuario", "Recurso", "Acción", "Resultado", "Política"])
        self.acl_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        mid.addWidget(self.acl_table, 2)
        layout.addLayout(mid)

        self.crypto_out = QPlainTextEdit()
        self.crypto_out.setReadOnly(True)
        self.crypto_out.setMaximumHeight(130)
        layout.addWidget(self.crypto_out)

        hint = QLabel(
            "Módulo 5: autenticación con hash salteado y bloqueo por intentos fallidos, control de acceso ACL, "
            "cifrado simétrico/asimétrico y comparativa VM vs Contenedores."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def run(self):
        payload = {
            "module": "security",
            "security": {
                "cipher": self.cipher.currentText(),
                "plaintext": self.plaintext.text(),
                "key": self.key.text(),
            },
        }
        try:
            data = run_kernel(payload, module="security")
        except Exception as exc:
            self.notify(str(exc), error=True)
            return

        sec = data.get("security", {})
        auth = sec.get("auth_log", [])
        self.auth_table.setRowCount(len(auth))
        for i, a in enumerate(auth):
            extra = a.get("session_token") or f"intentos={a.get('failed_attempts', 0)}"
            vals = [a.get("user"), "OK" if a.get("authenticated") else "FAIL", extra, a.get("reason")]
            for c, v in enumerate(vals):
                self.auth_table.setItem(i, c, QTableWidgetItem(str(v)))

        acl = sec.get("access_log", [])
        self.acl_table.setRowCount(len(acl))
        for i, r in enumerate(acl):
            vals = [
                r.get("user"),
                r.get("resource"),
                r.get("action"),
                "ALLOWED" if r.get("allowed") else "DENIED",
                r.get("reason"),
            ]
            for c, v in enumerate(vals):
                self.acl_table.setItem(i, c, QTableWidgetItem(str(v)))

        enc = sec.get("encryption", {})
        cipher_val = enc.get("ciphertext_hex") or str(enc.get("ciphertext_blocks"))
        self.crypto_out.setPlainText(
            f"Algoritmo: {enc.get('algorithm')}\n"
            f"Cifrado:   {cipher_val}\n"
            f"Descifrado:{enc.get('decrypted')} (integridad={enc.get('integrity_verified')})\n"
            f"Virtualización: VMs aislan hardware completo (mayor overhead); Contenedores comparten kernel host (arranque en ms)."
        )
        self.notify("Simulación de seguridad completada.")

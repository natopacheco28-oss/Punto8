from __future__ import annotations
import base64

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QFrame, QCheckBox
)

from app.core.paths import logo_path
from app.core.settings import load_settings, update_settings
from app.security.crypto import RateLimiter


def _obfuscate(text: str) -> str:
    """Codifica la contraseña guardada localmente para no dejarla en texto plano en config.json."""
    if not text:
        return ""
    raw = text.encode("utf-8")
    key = b"Punto8-local-login"
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    return base64.urlsafe_b64encode(xored).decode("ascii")


def _deobfuscate(token: str) -> str:
    if not token:
        return ""
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii"))
        key = b"Punto8-local-login"
        return bytes(b ^ key[i % len(key)] for i, b in enumerate(raw)).decode("utf-8")
    except Exception:
        return ""


class LoginDialog(QDialog):
    authenticated = Signal(object)

    def __init__(self, auth_service, parent=None):
        super().__init__(parent)
        self.auth = auth_service
        self.limiter = RateLimiter()
        self.setWindowTitle('Punto8 - Iniciar sesión')
        self.setModal(True)
        self.setMinimumSize(450, 560)
        self.resize(480, 620)
        self._build()
        self._load_saved_login()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(0)

        card = QFrame()
        card.setObjectName('LoginCard')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(34, 24, 34, 28)
        lay.setSpacing(12)
        accent_bar = QFrame()
        accent_bar.setFixedHeight(5)
        accent_bar.setStyleSheet('background:#F97316; border:none; border-radius:2px;')
        lay.addWidget(accent_bar)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        p = QPixmap(str(logo_path()))
        if not p.isNull():
            logo.setPixmap(p.scaled(170, 115, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            logo.setText('PUNTO8')
            logo.setStyleSheet('font-size:34px;font-weight:900;color:#0F1E33;')
        lay.addWidget(logo)

        title = QLabel('Bienvenido a Punto8')
        title.setObjectName('LoginTitle')
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)

        sub = QLabel('Ingresa tus credenciales para continuar')
        sub.setObjectName('LoginSub')
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)

        lay.addSpacing(8)
        u_lbl = QLabel('USUARIO'); u_lbl.setObjectName('MetricName')
        lay.addWidget(u_lbl)
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText('Nombre de usuario')
        self.user_input.setMinimumHeight(42)
        lay.addWidget(self.user_input)

        p_lbl = QLabel('CONTRASEÑA'); p_lbl.setObjectName('MetricName')
        lay.addWidget(p_lbl)
        pw_row = QHBoxLayout(); pw_row.setSpacing(8)
        self.pass_input = QLineEdit()
        self.pass_input.setPlaceholderText('Contraseña')
        self.pass_input.setEchoMode(QLineEdit.Password)
        self.pass_input.setMinimumHeight(42)
        self.pass_input.returnPressed.connect(self._login)
        pw_row.addWidget(self.pass_input, 1)
        self.toggle_pw = QPushButton('Mostrar')
        self.toggle_pw.setProperty('variant', 'secondary')
        self.toggle_pw.setFixedWidth(96)
        self.toggle_pw.setMinimumHeight(42)
        self.toggle_pw.clicked.connect(self._toggle_password)
        pw_row.addWidget(self.toggle_pw)
        lay.addLayout(pw_row)

        self.remember_check = QCheckBox('Recordar usuario y contraseña')
        self.remember_check.setChecked(False)
        lay.addWidget(self.remember_check)

        self.msg = QLabel(' ')
        self.msg.setObjectName('Hint')
        self.msg.setWordWrap(True)
        self.msg.setStyleSheet('color:#DC2626; font-weight:700; min-height:18px;')
        lay.addWidget(self.msg)

        self.btn = QPushButton('Iniciar sesión')
        self.btn.setProperty('variant', 'orange')
        self.btn.setProperty('size', 'lg')
        self.btn.setMinimumHeight(48)
        self.btn.clicked.connect(self._login)
        lay.addWidget(self.btn)

        lay.addSpacing(8)
        foot = QLabel('Punto8 · Sistema POS profesional')
        foot.setAlignment(Qt.AlignCenter)
        foot.setObjectName('Hint')
        lay.addWidget(foot)

        root.addStretch(1)
        root.addWidget(card)
        root.addStretch(1)

    def _toggle_password(self):
        if self.pass_input.echoMode() == QLineEdit.Password:
            self.pass_input.setEchoMode(QLineEdit.Normal)
            self.toggle_pw.setText('Ocultar')
        else:
            self.pass_input.setEchoMode(QLineEdit.Password)
            self.toggle_pw.setText('Mostrar')

    def _load_saved_login(self):
        settings = load_settings()
        login = settings.get('login', {}) or {}
        remember = bool(login.get('remember', False))
        username = str(login.get('saved_username', '') or '')
        password = _deobfuscate(str(login.get('saved_password', '') or ''))
        self.remember_check.setChecked(remember)
        if remember:
            if username:
                self.user_input.setText(username)
            if password:
                self.pass_input.setText(password)
            if username and password:
                self.btn.setFocus()
            elif username:
                self.pass_input.setFocus()

    def _persist_login(self, username: str, password: str):
        if self.remember_check.isChecked():
            update_settings({
                'login': {
                    'remember': True,
                    'saved_username': username,
                    'saved_password': _obfuscate(password),
                }
            })
        else:
            update_settings({
                'login': {
                    'remember': False,
                    'saved_username': '',
                    'saved_password': '',
                }
            })

    def _login(self):
        self.msg.setText(' ')
        try:
            self.limiter.check()
        except Exception as e:
            self.msg.setText(str(e))
            return
        username = self.user_input.text().strip()
        password = self.pass_input.text()
        if not username or not password:
            self.msg.setText('Ingresa usuario y contraseña.')
            return
        self.btn.setEnabled(False)
        self.btn.setText('Verificando...')
        try:
            user = self.auth.authenticate(username, password)
            self.limiter.reset()
            self._persist_login(username, password)
            self.accept()
        except Exception as e:
            self.limiter.fail()
            self.msg.setText(str(e))
            self.pass_input.selectAll()
            self.pass_input.setFocus()
        finally:
            self.btn.setEnabled(True)
            self.btn.setText('Iniciar sesión')

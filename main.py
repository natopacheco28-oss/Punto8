import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from app.core.paths import logo_path
from app.core.settings import load_settings, save_settings
from app.database.db import DB
from app.services.store import StoreService
from app.auth.service import AuthService
from app.hardware.hwid import compute_hwid
from app.ui.login import LoginDialog
from app.ui.main_window import MainWindow
from app.ui.styles.theme import QSS
from app.security.crypto import now_iso


def _check_hwid(auth: AuthService):
    settings = load_settings()
    sec = settings.setdefault('security', {})
    current = compute_hwid()
    stored = sec.get('hwid')
    if not stored:
        sec['hwid'] = current
        sec['last_hwid_check'] = now_iso()
        settings['security'] = sec
        save_settings(settings)
        auth.audit(None, 'system', 'hwid_registered', 'HWID inicial registrado')
        return
    if stored != current:
        # Different machine: invalidate client credentials but KEEP business data.
        auth.invalidate_client_credentials('system')
        sec['hwid'] = current
        sec['last_hwid_check'] = now_iso()
        sec['hwid_reset_at'] = now_iso()
        settings['security'] = sec
        save_settings(settings)
        auth.audit(None, 'system', 'hwid_mismatch', 'HWID diferente detectado: credenciales de cliente restablecidas')
        QMessageBox.warning(None, 'Verificación de equipo',
            'Se detectó que Punto8 se está ejecutando en un equipo diferente al autorizado.\n\n'
            'Por seguridad, las credenciales locales del cliente fueron restablecidas.\n'
            'Los datos comerciales NO fueron borrados.\n\n'
            'Inicia sesión con la cuenta de administrador para configurar nuevamente el acceso.')


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Punto8')
    app.setOrganizationName('Punto8')
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    lp = logo_path()
    if lp.exists():
        app.setWindowIcon(QIcon(str(lp)))
    app.setStyleSheet(QSS)

    db = DB()
    store = StoreService(db)
    auth = AuthService(db)
    _check_hwid(auth)

    while True:
        login = LoginDialog(auth)
        if login.exec() != LoginDialog.Accepted or not auth.current_user:
            break
        win = MainWindow(store, auth)
        screen = app.primaryScreen()
        if screen and screen.availableGeometry().width() <= 1440:
            win.showMaximized()
        else:
            win.show()
        app.exec()
        # if logout requested, loop back to login
        if not getattr(win, '_logout_requested', False):
            break
    app.quit()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

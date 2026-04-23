import sys

from PyQt5.QtWidgets import QApplication, QDialog

from ui.db_manager import init_db
from ui.login_dialog import LoginDialog
from ui.ui import LungNoduleForm


if __name__ == "__main__":
    init_db()
    app = QApplication(sys.argv)

    login = LoginDialog()
    if login.exec_() != QDialog.Accepted:
        sys.exit(0)

    window = LungNoduleForm(current_user=login.current_user)
    window.show()
    sys.exit(app.exec_())

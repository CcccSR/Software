"""登录界面模块。

这个文件负责展示登录窗口，并处理首次登录改密码流程。
使用途径：
- main.py 启动后直接弹出这个窗口。
"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QToolButton,
    QVBoxLayout,
)

from .account_dialogs import ChangePasswordDialog
from .db_manager import authenticate_user


def _password_row(layout, label_text, line_edit):
    """创建一个带显示/隐藏按钮的密码输入行。

    使用途径：
    - 登录窗口的密码输入框
    - 修改密码弹窗里的密码输入行
    """
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    line_edit.setEchoMode(QLineEdit.Password)
    toggle = QToolButton()
    toggle.setCheckable(True)
    toggle.setText("👁")
    toggle.setToolTip("显示/隐藏密码")
    toggle.setFixedWidth(38)

    def sync_state(checked):
        line_edit.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        toggle.setText("🙈" if checked else "👁")

    toggle.toggled.connect(sync_state)
    row.addWidget(line_edit, 1)
    row.addWidget(toggle)
    layout.addRow(label_text, row)


class LoginDialog(QDialog):
    """系统登录窗口。

    使用途径：
    - 程序启动后，用户先通过这个窗口登录。
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_user = None

        self.setWindowTitle("医生工作站登录")
        self.setMinimumSize(560, 360)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 22, 22, 22)

        card = QFrame()
        card.setObjectName("loginCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 28, 28, 28)
        card_layout.setSpacing(14)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(35)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 70))
        card.setGraphicsEffect(shadow)

        title = QLabel("肺结节风险评估工作站")
        title.setStyleSheet("font-size: 26px; font-weight: 800; color: #12324a;")
        subtitle = QLabel("仅限授权医护人员使用")
        subtitle.setStyleSheet("font-size: 15px; color: #6a7a8d;")
        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.setLabelAlignment(Qt.AlignRight)

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("请输入账号")
        self.username_edit.setClearButtonEnabled(True)

        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("请输入密码")
        self.password_edit.setClearButtonEnabled(True)

        form.addRow("账号", self.username_edit)
        _password_row(form, "密码", self.password_edit)
        card_layout.addLayout(form)

        self.hint = QLabel("默认管理员：admin / admin123")
        self.hint.setStyleSheet("color: #8a96a6; font-size: 14px;")
        card_layout.addWidget(self.hint)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        self.btn_change_pwd = QPushButton("修改密码")
        self.btn_cancel = QPushButton("取消")
        self.btn_login = QPushButton("登录")
        btn_row.addWidget(self.btn_change_pwd)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_login)
        card_layout.addLayout(btn_row)

        outer.addWidget(card)
        self.setStyleSheet(
            """
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #dce9f7, stop:1 #f6f9fc);
            }
            #loginCard {
                background: rgba(255, 255, 255, 0.96);
                border-radius: 20px;
            }
            QLineEdit {
                background: white;
                border: 1px solid #cad7e6;
                border-radius: 10px;
                padding: 10px 12px;
                font-size: 16px;
            }
            QLineEdit:focus { border: 2px solid #4f8fd8; }
            QPushButton {
                min-width: 92px;
                padding: 10px 16px;
                border: none;
                border-radius: 10px;
                color: white;
                font-weight: 600;
            }
            """
        )
        self.btn_change_pwd.setStyleSheet("background: #8b5cf6;")
        self.btn_cancel.setStyleSheet("background: #8a96a6;")
        self.btn_login.setStyleSheet("background: #1f9d63;")

        self.btn_login.clicked.connect(self.handle_login)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_change_pwd.clicked.connect(self.open_change_password)
        self.password_edit.returnPressed.connect(self.handle_login)

    def open_change_password(self):
        """打开独立的修改密码窗口。

        使用途径：
        - 登录页的“修改密码”按钮调用。
        """
        dialog = ChangePasswordDialog(parent=self)
        dialog.exec_()

    def handle_login(self):
        """处理登录动作，并在需要时强制首次改密。

        使用途径：
        - 点击“登录”按钮
        - 在密码框中按回车
        """
        username = self.username_edit.text().strip()
        password = self.password_edit.text()

        if not username or not password:
            QMessageBox.warning(self, "提示", "请输入账号和密码。")
            return

        user = authenticate_user(username, password)
        if not user:
            QMessageBox.warning(self, "登录失败", "账号或密码错误，或者账号已被停用。")
            return

        if user.get("must_change_password"):
            # Force first-login password rotation before allowing the user into the main window.
            dialog = ChangePasswordDialog(
                username=user["username"],
                require_old_password=False,
                clear_must_change_password=True,
                parent=self,
            )
            result = dialog.exec_()
            if not dialog.password_updated:
                QMessageBox.information(self, "提示", "请先修改初始密码后再进入系统。")
                return
            user = authenticate_user(username, dialog.new_password_edit.text())
            if not user:
                QMessageBox.warning(self, "登录失败", "密码已修改，请使用新密码重新登录。")
                return
            if user.get("must_change_password"):
                QMessageBox.warning(self, "登录失败", "首次密码修改未完成，请重新设置一次密码。")
                return

        self.current_user = user
        self.current_user["must_change_password"] = False
        self.accept()

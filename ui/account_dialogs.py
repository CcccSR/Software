from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .db_manager import (
    change_password,
    clear_must_change_password,
    create_user,
    delete_user,
    list_audit_logs,
    list_users,
    reset_user_password,
    set_user_password,
    set_user_active,
    update_user_role,
)


ROLE_LABELS = {"admin": "管理员", "doctor": "医生", "nurse": "护士", "viewer": "访客"}


def dialog_stylesheet():
    return """
    QDialog {
        background: #f5f8fc;
        color: #173a67;
        font-family: Microsoft YaHei;
        font-size: 14px;
    }
    QLabel { color: #173a67; }
    QLineEdit, QComboBox, QSpinBox, QTextEdit, QTableWidget {
        background: white;
        border: 1px solid #c7d8ee;
        border-radius: 12px;
        padding: 8px 10px;
    }
    QHeaderView::section {
        background: #e9f0f8;
        color: #173a67;
        border: none;
        border-bottom: 1px solid #c7d8ee;
        padding: 10px;
        font-weight: 800;
    }
    QTableWidget {
        gridline-color: #e4edf7;
        selection-background-color: #dfeafe;
        selection-color: #173a67;
    }
    QPushButton {
        background: white;
        border: 1px solid #c7d8ee;
        border-radius: 12px;
        padding: 10px 14px;
        color: #173a67;
        font-weight: 800;
        min-height: 38px;
    }
    QPushButton:hover { border-color: #7aa3d6; }
    QToolButton {
        background: #eef3fb;
        border: 1px solid #c7d8ee;
        border-radius: 10px;
        padding: 6px 10px;
        font-weight: 700;
        color: #305985;
    }
    """


def style_dialog(dialog):
    dialog.setStyleSheet(dialog_stylesheet())


def role_text(role):
    return ROLE_LABELS.get(role, role)


def status_text(active):
    return "启用中" if active else "已停用"


def _password_row(layout, label_text, line_edit):
    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    line_edit.setEchoMode(QLineEdit.Password)
    toggle = QToolButton()
    toggle.setCheckable(True)
    toggle.setText("显示")
    toggle.setFixedWidth(64)

    def sync_state(checked):
        line_edit.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        toggle.setText("隐藏" if checked else "显示")

    toggle.toggled.connect(sync_state)
    row.addWidget(line_edit, 1)
    row.addWidget(toggle)
    layout.addRow(label_text, row_widget)


class BaseStyledDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        style_dialog(self)

    def build_header(self, title, subtitle):
        box = QFrame()
        box.setStyleSheet("QFrame { background: #edf3fb; border: 1px solid #d7e4f4; border-radius: 18px; }")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 20px; font-weight: 900; color: #163f72;")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setWordWrap(True)
        subtitle_label.setStyleSheet("color: #5e7898; font-size: 13px;")
        layout.addWidget(title_label)
        layout.addWidget(subtitle_label)
        return box


class ChangePasswordDialog(BaseStyledDialog):
    def __init__(self, username="", require_old_password=True, clear_must_change_password=True, parent=None):
        super().__init__(parent)
        self.require_old_password = require_old_password
        self.clear_must_change_password = clear_must_change_password
        self.password_updated = False

        self.setWindowTitle("修改密码")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)
        root.addWidget(self.build_header("修改密码", "建议定期更新密码，保护患者数据和账号安全。"))

        form_card = QFrame()
        form_card.setStyleSheet("QFrame { background: white; border: 1px solid #d7e4f4; border-radius: 18px; }")
        form_layout = QFormLayout(form_card)
        form_layout.setContentsMargins(18, 18, 18, 18)
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight)

        self.username_edit = QLineEdit(username)
        self.old_password_edit = QLineEdit()
        self.new_password_edit = QLineEdit()
        self.confirm_edit = QLineEdit()
        if username:
            self.username_edit.setReadOnly(True)

        form_layout.addRow("用户名", self.username_edit)
        if require_old_password:
            _password_row(form_layout, "当前密码", self.old_password_edit)
        _password_row(form_layout, "新密码", self.new_password_edit)
        _password_row(form_layout, "确认密码", self.confirm_edit)
        root.addWidget(form_card)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_ok = QPushButton("确认修改")
        self.btn_ok.setStyleSheet("QPushButton { background: #e9f7ef; border: 1px solid #b8e0c3; color: #0f8a55; font-weight: 900; }")
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        root.addLayout(row)

        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok.clicked.connect(self.handle_ok)

    def handle_ok(self):
        username = self.username_edit.text().strip()
        old_password = self.old_password_edit.text()
        new_password = self.new_password_edit.text()
        confirm = self.confirm_edit.text()
        if not username:
            QMessageBox.warning(self, "提示", "请输入用户名。")
            return
        if self.require_old_password and not old_password:
            QMessageBox.warning(self, "提示", "请输入当前密码。")
            return
        if len(new_password) < 6:
            QMessageBox.warning(self, "提示", "新密码至少需要 6 位。")
            return
        if new_password != confirm:
            QMessageBox.warning(self, "提示", "两次输入的新密码不一致。")
            return
        try:
            if self.require_old_password:
                change_password(username, old_password, new_password)
            else:
                set_user_password(username, new_password, must_change_password=not self.clear_must_change_password)
                if self.clear_must_change_password:
                    clear_must_change_password(username)
        except ValueError as exc:
            QMessageBox.warning(self, "修改失败", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "修改失败", str(exc))
            return
        self.password_updated = True
        QMessageBox.information(self, "成功", "密码已经更新。")
        self.accept()


class CreateUserDialog(BaseStyledDialog):
    def __init__(self, parent=None, actor_username="system"):
        super().__init__(parent)
        self.actor_username = actor_username
        self.setWindowTitle("新建用户")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)
        root.addWidget(self.build_header("新建用户", "创建新账号后，系统会要求对方首次登录时修改密码。"))

        form_card = QFrame()
        form_card.setStyleSheet("QFrame { background: white; border: 1px solid #d7e4f4; border-radius: 18px; }")
        form = QFormLayout(form_card)
        form.setContentsMargins(18, 18, 18, 18)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight)
        self.username_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.confirm_edit = QLineEdit()
        self.role_combo = QComboBox()
        self.role_combo.addItems(["nurse", "doctor", "admin"])
        form.addRow("用户名", self.username_edit)
        _password_row(form, "初始密码", self.password_edit)
        _password_row(form, "确认密码", self.confirm_edit)
        form.addRow("账号角色", self.role_combo)
        root.addWidget(form_card)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_ok = QPushButton("创建账号")
        self.btn_ok.setStyleSheet("QPushButton { background: #eef2ff; border: 1px solid #c9d4ff; color: #2447c9; font-weight: 900; }")
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        root.addLayout(row)

        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok.clicked.connect(self.handle_ok)

    def handle_ok(self):
        username = self.username_edit.text().strip()
        password = self.password_edit.text()
        confirm = self.confirm_edit.text()
        role = self.role_combo.currentText()
        if not username:
            QMessageBox.warning(self, "提示", "请输入用户名。")
            return
        if len(password) < 6:
            QMessageBox.warning(self, "提示", "密码至少需要 6 位。")
            return
        if password != confirm:
            QMessageBox.warning(self, "提示", "两次输入的密码不一致。")
            return
        try:
            create_user(username, password, role=role, actor_username=self.actor_username)
        except ValueError as exc:
            QMessageBox.warning(self, "创建失败", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "创建失败", str(exc))
            return
        QMessageBox.information(self, "成功", "新用户已创建。")
        self.accept()


class UserAdminDialog(BaseStyledDialog):
    def __init__(self, parent=None, actor_username="system"):
        super().__init__(parent)
        self.actor_username = actor_username
        self._create_user_dialog = None
        self.setWindowTitle("用户管理")
        self.setMinimumSize(1080, 640)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)
        root.addWidget(self.build_header("用户管理", "查看账号状态、调整角色、重置密码，让科室协作更顺畅。"))

        top_cards = QHBoxLayout()
        top_cards.setSpacing(10)
        self.summary_total = self._stat_card("账号总数", "0", "#f7faff", "#2447c9")
        self.summary_active = self._stat_card("启用账号", "0", "#f4fbf6", "#0f8a55")
        self.summary_admin = self._stat_card("管理员", "0", "#fffaf0", "#a45a00")
        top_cards.addWidget(self.summary_total)
        top_cards.addWidget(self.summary_active)
        top_cards.addWidget(self.summary_admin)
        root.addLayout(top_cards)

        table_card = QFrame()
        table_card.setStyleSheet("QFrame { background: white; border: 1px solid #d7e4f4; border-radius: 18px; }")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(16, 16, 16, 16)
        table_layout.setSpacing(12)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["头像", "用户名", "角色", "状态", "创建时间", "最近登录", "说明"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

        action_panel = QFrame()
        action_panel.setStyleSheet("QFrame { background: #f8fbff; border: 1px solid #d7e4f4; border-radius: 18px; }")
        action_layout = QGridLayout(action_panel)
        action_layout.setContentsMargins(16, 16, 16, 16)
        action_layout.setHorizontalSpacing(10)
        action_layout.setVerticalSpacing(10)

        self.btn_refresh = QPushButton("↻ 刷新")
        self.btn_create = QPushButton("＋ 新建用户")
        self.btn_role = QPushButton("⚙ 调整角色")
        self.btn_toggle = QPushButton("◐ 启用/停用")
        self.btn_reset = QPushButton("🔑 重置密码")
        self.btn_delete = QPushButton("✕ 删除用户")
        self.btn_close = QPushButton("完成")

        self.btn_create.setStyleSheet("QPushButton { background: #eef2ff; border: 1px solid #c9d4ff; color: #2447c9; font-weight: 900; }")
        self.btn_reset.setStyleSheet("QPushButton { background: #fff6e5; border: 1px solid #f0d7a6; color: #a45a00; font-weight: 900; }")
        self.btn_delete.setStyleSheet("QPushButton { background: #fff0f3; border: 1px solid #f1c2cc; color: #c42548; font-weight: 900; }")

        action_layout.addWidget(self.btn_refresh, 0, 0)
        action_layout.addWidget(self.btn_create, 0, 1)
        action_layout.addWidget(self.btn_role, 0, 2)
        action_layout.addWidget(self.btn_toggle, 1, 0)
        action_layout.addWidget(self.btn_reset, 1, 1)
        action_layout.addWidget(self.btn_delete, 1, 2)
        action_layout.addWidget(self.btn_close, 0, 3, 2, 1)
        root.addWidget(action_panel)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_create.clicked.connect(self.create_account)
        self.btn_role.clicked.connect(self.change_role)
        self.btn_toggle.clicked.connect(self.toggle_active)
        self.btn_reset.clicked.connect(self.reset_password)
        self.btn_delete.clicked.connect(self.delete_selected_user)
        self.btn_close.clicked.connect(self.accept)
        self.refresh()

    def _stat_card(self, title, value, bg, color):
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {bg}; border: 1px solid #d7e4f4; border-radius: 14px; }}")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 12px; color: #5f7695; font-weight: 700;")
        value_label = QLabel(value)
        value_label.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {color};")
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        card._value_label = value_label
        return card

    def selected_user(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        return self.table.item(row, 1).data(Qt.UserRole)

    def refresh(self):
        users = list_users()
        self.table.setRowCount(len(users))
        for row_idx, user in enumerate(users):
            avatar = QTableWidgetItem((user["username"][:1] or "?").upper())
            avatar.setTextAlignment(Qt.AlignCenter)
            avatar.setForeground(QColor("#2447c9"))
            avatar.setBackground(QColor("#eef2ff"))

            username_item = QTableWidgetItem(user["username"])
            username_item.setData(Qt.UserRole, user)
            role_item = QTableWidgetItem(role_text(user["role"]))
            status_item = QTableWidgetItem(status_text(user["is_active"]))
            created_item = QTableWidgetItem(user.get("created_at") or "-")
            login_item = QTableWidgetItem(user.get("last_login") or "尚未登录")
            notes = []
            if user.get("must_change_password"):
                notes.append("首次登录需改密")
            if user["role"] == "admin":
                notes.append("具备系统管理权限")
            note_item = QTableWidgetItem("，".join(notes) if notes else "账号状态正常")

            for col_idx, item in enumerate([avatar, username_item, role_item, status_item, created_item, login_item, note_item]):
                self.table.setItem(row_idx, col_idx, item)

            if not user["is_active"]:
                for col in range(self.table.columnCount()):
                    cell = self.table.item(row_idx, col)
                    if cell:
                        cell.setForeground(QColor("#7b8ca4"))

        self.summary_total._value_label.setText(str(len(users)))
        self.summary_active._value_label.setText(str(sum(1 for u in users if u["is_active"])))
        self.summary_admin._value_label.setText(str(sum(1 for u in users if u["role"] == "admin")))
        if users:
            self.table.selectRow(0)

    def create_account(self):
        self._create_user_dialog = CreateUserDialog(self, actor_username=self.actor_username)
        self._create_user_dialog.finished.connect(self._on_create_account_finished)
        self._create_user_dialog.open()

    def _on_create_account_finished(self, result):
        self._create_user_dialog = None
        if result == QDialog.Accepted:
            self.refresh()

    def change_role(self):
        user = self.selected_user()
        if not user:
            QMessageBox.warning(self, "提示", "请先选择一个用户。")
            return
        role, ok = QInputDialog.getItem(self, "调整角色", f"请选择 {user['username']} 的新角色：", ["nurse", "doctor", "admin"], 0, False)
        if not ok:
            return
        try:
            update_user_role(user["id"], role, actor_username=self.actor_username)
        except Exception as exc:
            QMessageBox.critical(self, "操作失败", str(exc))
            return
        self.refresh()

    def toggle_active(self):
        user = self.selected_user()
        if not user:
            QMessageBox.warning(self, "提示", "请先选择一个用户。")
            return
        try:
            set_user_active(user["id"], not user["is_active"], actor_username=self.actor_username)
        except Exception as exc:
            QMessageBox.critical(self, "操作失败", str(exc))
            return
        self.refresh()

    def reset_password(self):
        user = self.selected_user()
        if not user:
            QMessageBox.warning(self, "提示", "请先选择一个用户。")
            return
        pwd, ok = QInputDialog.getText(self, "重置密码", f"请输入 {user['username']} 的新密码：", QLineEdit.Password)
        if not ok:
            return
        if len(pwd) < 6:
            QMessageBox.warning(self, "提示", "新密码至少需要 6 位。")
            return
        try:
            reset_user_password(user["username"], pwd, actor_username=self.actor_username)
        except Exception as exc:
            QMessageBox.critical(self, "操作失败", str(exc))
            return
        QMessageBox.information(self, "成功", "密码已重置。")
        self.refresh()

    def delete_selected_user(self):
        user = self.selected_user()
        if not user:
            QMessageBox.warning(self, "提示", "请先选择一个用户。")
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除用户 {user['username']} 吗？如果该账号已有历史记录，系统会自动改为停用。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            result = delete_user(user["id"], actor_username=self.actor_username)
        except Exception as exc:
            QMessageBox.critical(self, "操作失败", str(exc))
            return
        QMessageBox.information(self, "成功", "用户已删除。" if result == "deleted" else "该用户已有历史记录，已自动调整为停用。")
        self.refresh()


class AuditLogDialog(BaseStyledDialog):
    ACTION_LABELS = {
        "login_success": "登录系统",
        "create_user": "创建用户",
        "update_role": "调整角色",
        "set_user_active": "启用或停用账号",
        "reset_password": "重置密码",
        "delete_user": "删除用户",
        "set_password": "设置密码",
        "change_password": "修改密码",
        "create_visit": "新增病例记录",
        "update_visit": "更新病例记录",
        "delete_visit": "删除病例记录",
        "export_excel": "导出 Excel",
    }
    TARGET_LABELS = {"user": "账号", "visit": "病例记录", "export": "导出文件"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logs = []
        self.setWindowTitle("操作日志")
        self.setMinimumSize(1180, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)
        root.addWidget(self.build_header("操作日志", "帮助大家快速看清楚：是谁，在什么时间，对谁或哪条记录做了什么。"))

        filter_card = QFrame()
        filter_card.setStyleSheet("QFrame { background: white; border: 1px solid #d7e4f4; border-radius: 18px; }")
        filter_row = QHBoxLayout(filter_card)
        filter_row.setContentsMargins(16, 16, 16, 16)
        filter_row.setSpacing(10)
        self.username_filter = QLineEdit()
        self.username_filter.setPlaceholderText("按操作人筛选")
        self.action_filter = QLineEdit()
        self.action_filter.setPlaceholderText("按操作类型筛选")
        self.limit_box = QSpinBox()
        self.limit_box.setRange(10, 5000)
        self.limit_box.setValue(300)
        self.limit_box.setPrefix("最近 ")
        self.limit_box.setSuffix(" 条")
        self.btn_refresh = QPushButton("刷新")
        self.btn_close = QPushButton("关闭")
        filter_row.addWidget(self.username_filter, 2)
        filter_row.addWidget(self.action_filter, 2)
        filter_row.addWidget(self.limit_box, 1)
        filter_row.addWidget(self.btn_refresh, 1)
        filter_row.addWidget(self.btn_close, 1)
        root.addWidget(filter_card)

        content = QHBoxLayout()
        content.setSpacing(16)
        table_card = QFrame()
        table_card.setStyleSheet("QFrame { background: white; border: 1px solid #d7e4f4; border-radius: 18px; }")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(16, 16, 16, 16)
        table_title = QLabel("日志列表")
        table_title.setStyleSheet("font-size: 18px; font-weight: 900; color: #163f72;")
        table_layout.addWidget(table_title)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["操作人", "时间", "做了什么", "对象", "结果", "简述"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        table_layout.addWidget(self.table, 1)

        detail_card = QFrame()
        detail_card.setStyleSheet("QFrame { background: #fffdf8; border: 1px solid #ecd9a6; border-radius: 18px; }")
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(16, 16, 16, 16)
        detail_title = QLabel("详细说明")
        detail_title.setStyleSheet("font-size: 18px; font-weight: 900; color: #8c5b00;")
        self.detail_box = QTextEdit()
        self.detail_box.setReadOnly(True)
        self.detail_box.setStyleSheet("QTextEdit { background: #fffefb; border: 1px solid #ecd9a6; border-radius: 14px; line-height: 1.7; }")
        detail_layout.addWidget(detail_title)
        detail_layout.addWidget(self.detail_box, 1)

        content.addWidget(table_card, 3)
        content.addWidget(detail_card, 2)
        root.addLayout(content, 1)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_close.clicked.connect(self.accept)
        self.username_filter.textChanged.connect(self.refresh)
        self.action_filter.textChanged.connect(self.refresh)
        self.limit_box.valueChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.update_detail_panel)
        self.refresh()

    def _describe_target(self, log):
        label = self.TARGET_LABELS.get(log.get("target_type") or "", log.get("target_type") or "记录")
        target_id = log.get("target_id")
        return f"{label} {target_id}" if target_id else label

    def _friendly_sentence(self, log):
        actor = log.get("username") or "系统"
        action = self.ACTION_LABELS.get(log.get("action") or "", log.get("action") or "")
        detail = (log.get("detail") or "").strip()
        if detail:
            if log.get("action") == "export_excel":
                return f"{actor} 导出了一个 Excel 文件。"
            return f"{actor} 执行了“{action}”，说明：{detail}"
        return f"{actor} 执行了“{action}”。"

    def refresh(self):
        self._logs = list_audit_logs(
            limit=self.limit_box.value(),
            username=self.username_filter.text().strip() or None,
            action=self.action_filter.text().strip() or None,
        )
        self.table.setRowCount(len(self._logs))
        for row_idx, log in enumerate(self._logs):
            values = [
                log.get("username") or "系统",
                log.get("created_at") or "-",
                self.ACTION_LABELS.get(log.get("action") or "", log.get("action") or ""),
                self._describe_target(log),
                "已完成",
                self._friendly_sentence(log),
            ]
            for col_idx, value in enumerate(values):
                self.table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
        if self._logs:
            self.table.selectRow(0)
        else:
            self.detail_box.clear()

    def update_detail_panel(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._logs):
            self.detail_box.clear()
            return
        log = self._logs[row]
        text = (
            f"这条记录的意思是：\n{self._friendly_sentence(log)}\n\n"
            f"操作人：{log.get('username') or '系统'}\n"
            f"操作时间：{log.get('created_at') or '-'}\n"
            f"操作类型：{self.ACTION_LABELS.get(log.get('action') or '', log.get('action') or '')}\n"
            f"操作对象：{self._describe_target(log)}\n"
            f"补充说明：{log.get('detail') or '无'}\n"
        )
        self.detail_box.setPlainText(text)

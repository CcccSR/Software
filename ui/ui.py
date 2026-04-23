import os

import numpy as np
import torch
from PyQt5.QtCore import QDate, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from button import delete_data, export_excel, next_patient, predict_P, previous_patient, update_current_record
from model import MLPModel, featureGen
from Patients import PatientRepository, PatientService
from .account_dialogs import AuditLogDialog, ChangePasswordDialog, UserAdminDialog


class PatientSelectDialog(QDialog):
    def __init__(self, patients, parent=None):
        super().__init__(parent)
        self.patients = patients
        self.selected_patient_id = None
        self.setWindowTitle("选择患者")
        self.setMinimumWidth(760)
        layout = QVBoxLayout(self)
        tip = QLabel("系统检测到同名患者，请选择已有患者，或者继续新建。")
        tip.setWordWrap(True)
        layout.addWidget(tip)
        self.list_widget = QListWidget()
        for patient in self.patients:
            patient_id = patient["id"]
            name = patient["name"]
            medical_record_no = patient.get("medical_record_no") or "未填写病案号"
            gender = "男" if patient["gender"] == 1 else "女"
            birth_date = patient.get("birth_date") or "未知"
            visit_count = patient["visit_count"]
            last_visit = patient["last_visit"] or "暂无"
            last_prob = patient["last_prob"]
            prob_text = "未预测" if last_prob is None else f"{last_prob:.5f}"
            item = QListWidgetItem(
                f"患者 ID：{patient_id}\n病案号：{medical_record_no}  姓名：{name}  性别：{gender}  出生日期：{birth_date}\n"
                f"就诊次数：{visit_count}  最近就诊：{last_visit}  最近风险：{prob_text}"
            )
            item.setData(Qt.UserRole, patient_id)
            self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        layout.addWidget(self.list_widget)
        row = QHBoxLayout()
        self.btn_new = QPushButton("＋ 新建患者")
        self.btn_use = QPushButton("✓ 使用已有患者")
        self.btn_cancel = QPushButton("取消")
        self.btn_new.clicked.connect(self.choose_new)
        self.btn_use.clicked.connect(self.choose_existing)
        self.btn_cancel.clicked.connect(self.reject)
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_use)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)

    def choose_existing(self):
        item = self.list_widget.currentItem()
        if not item:
            QMessageBox.warning(self, "提示", "请先选择一位患者。")
            return
        self.selected_patient_id = item.data(Qt.UserRole)
        self.accept()

    def choose_new(self):
        self.selected_patient_id = None
        self.done(2)


class LungNoduleForm(QWidget):
    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user or {"username": "guest", "role": "viewer"}
        self.current_patient_id = None
        self.current_visit_id = None
        self.patient_rows = []
        self.filtered_patients = []
        self.visit_rows = []
        self.clinical_widgets = {}
        self.ct_widgets = {}
        self.patient_sort_mode = "name"
        self.mlp_model = None
        self.combo_map = {
            "Gender": {"男": 1, "女": 0},
            "SmokingHistory": {"是": 1, "否": 0},
            "PersonalTumorHistory": {"是": 1, "否": 0},
            "FamilyTumorHistory": {"是": 1, "否": 0},
            "Diabetes": {"是": 1, "否": 0},
            "NoduleLocation": {"右上": 1, "右中": 2, "右下": 3, "左上": 4, "左下": 5},
            "UpperLobe": {"是": 1, "否": 0},
            "Calcification": {"是": 1, "否": 0},
            "Lobulation": {"是": 1, "否": 0},
            "Burr": {"是": 1, "否": 0},
            "Margin": {"清晰": 0, "模糊": 1},
            "VacuoleSign": {"是": 1, "否": 0},
            "PleuralIndentationSign": {"是": 1, "否": 0},
            "BronchialAFSign": {"是": 1, "否": 0},
            "VascularConvergenceSign": {"是": 1, "否": 0},
            "NoduleDensity": {"磨玻璃": 1, "半实性": 2, "实性": 3},
        }
        self.reverse_combo_map = {key: {value: text for text, value in mapping.items()} for key, mapping in self.combo_map.items()}
        self.patient_list_widget = QListWidget()
        self.visit_list_widget = QListWidget()
        self.setWindowTitle(f"肺结节风险预测系统 - {self.current_user.get('username', 'guest')} ({self._role_name(self.current_user.get('role', 'viewer'))})")
        self.setMinimumSize(1420, 860)
        self.init_ui()
        self.load_patient_list()
        self.clear_form()
        self.apply_permissions()

    def init_ui(self):
        self.setStyleSheet(
            """
            QWidget { background: #f5f8fc; color: #173a67; font-family: Microsoft YaHei; font-size: 15px; }
            QGroupBox { background: #eef3f9; border: 1px solid #c7d8ee; border-radius: 18px; font-weight: 900; font-size: 18px; margin-top: 18px; padding-top: 18px; color: #163f72; }
            QGroupBox::title { subcontrol-origin: margin; left: 18px; padding: 0 8px; }
            QLineEdit, QComboBox, QDateEdit, QListWidget { background: white; border: 1px solid #c7d8ee; border-radius: 12px; padding: 10px 14px; selection-background-color: #d9e7fb; selection-color: #173a67; font-size: 15px; }
            QPushButton { background: white; border: 1px solid #c7d8ee; border-radius: 12px; padding: 10px 14px; color: #173a67; font-weight: 900; font-size: 15px; }
            QPushButton:hover { border-color: #8fb3df; }
            QListWidget::item { padding: 12px 10px; margin: 4px 0; border-radius: 10px; }
            QListWidget::item:selected { background: #dfeafe; color: #173a67; }
            #operatorName { font-size: 19px; font-weight: 900; color: #163f72; }
            #operatorMeta { color: #5f7695; font-size: 13px; }
            """
        )

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(18)

        left_panel = QVBoxLayout()
        left_panel.setSpacing(18)
        patient_group = QGroupBox("患者检索")
        patient_layout = QVBoxLayout()
        patient_layout.setSpacing(12)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入姓名或病案号搜索患者")
        self.search_input.textChanged.connect(self.filter_patient_list)
        patient_layout.addWidget(self.search_input)
        sort_row = QHBoxLayout()
        self.btn_sort_name = QPushButton("按姓名")
        self.btn_sort_recent = QPushButton("最近就诊")
        sort_row.addWidget(self.btn_sort_name)
        sort_row.addWidget(self.btn_sort_recent)
        patient_layout.addLayout(sort_row)
        patient_layout.addWidget(self.patient_list_widget)
        patient_group.setLayout(patient_layout)

        visit_group = QGroupBox("历史就诊记录")
        visit_layout = QVBoxLayout()
        visit_layout.setSpacing(12)
        visit_layout.addWidget(self.visit_list_widget)
        nav_row = QHBoxLayout()
        self.btn_up = QPushButton("◂ 上一条")
        self.btn_down = QPushButton("下一条 ▸")
        nav_row.addWidget(self.btn_up)
        nav_row.addWidget(self.btn_down)
        visit_layout.addLayout(nav_row)
        visit_group.setLayout(visit_layout)
        left_panel.addWidget(patient_group, 4)
        left_panel.addWidget(visit_group, 3)

        right_panel = QHBoxLayout()
        right_panel.setSpacing(18)
        content_panel = QVBoxLayout()
        content_panel.setSpacing(18)
        form_row = QHBoxLayout()
        form_row.setSpacing(18)

        clinical_group = QGroupBox("临床特征")
        clinical_layout = QGridLayout()
        clinical_layout.setHorizontalSpacing(8)
        clinical_layout.setVerticalSpacing(8)
        self.fields_clinical = {
            "Name": ("姓名", "line", None),
            "MedicalRecordNo": ("病案号", "line", None),
            "BirthDate": ("出生日期", "date", None),
            "Age(year)": ("年龄", "line", "岁"),
            "Gender": ("性别", "combo", ["男", "女"]),
            "SmokingHistory": ("吸烟史", "combo", ["是", "否"]),
            "PersonalTumorHistory": ("个人肿瘤史", "combo", ["是", "否"]),
            "FamilyTumorHistory": ("家族肿瘤史", "combo", ["是", "否"]),
            "Diabetes": ("糖尿病", "combo", ["是", "否"]),
        }
        self._build_form(clinical_layout, self.fields_clinical, self.clinical_widgets)
        self.clinical_widgets["Age(year)"].setReadOnly(True)
        self.clinical_widgets["BirthDate"].dateChanged.connect(self.update_age_from_birthdate)
        clinical_group.setLayout(clinical_layout)

        ct_group = QGroupBox("CT 影像特征")
        ct_layout = QGridLayout()
        ct_layout.setHorizontalSpacing(8)
        ct_layout.setVerticalSpacing(8)
        self.fields_ct = {
            "NoduleLongDiameter(mm)": ("结节长径", "line", "mm"),
            "NoduleShortDiameter(mm)": ("结节短径", "line", "mm"),
            "NoduleLocation": ("位置", "combo", ["右上", "右中", "右下", "左上", "左下"]),
            "UpperLobe": ("上叶", "combo", ["是", "否"]),
            "Calcification": ("钙化", "combo", ["是", "否"]),
            "Lobulation": ("分叶", "combo", ["是", "否"]),
            "Burr": ("毛刺", "combo", ["是", "否"]),
            "Margin": ("边界", "combo", ["清晰", "模糊"]),
            "VacuoleSign": ("空泡征", "combo", ["是", "否"]),
            "PleuralIndentationSign": ("胸膜牵拉征", "combo", ["是", "否"]),
            "BronchialAFSign": ("支气管充气征", "combo", ["是", "否"]),
            "VascularConvergenceSign": ("血管集束征", "combo", ["是", "否"]),
            "NoduleDensity": ("密度", "combo", ["磨玻璃", "半实性", "实性"]),
        }
        self._build_form(ct_layout, self.fields_ct, self.ct_widgets)
        ct_group.setLayout(ct_layout)

        form_row.addWidget(clinical_group)
        form_row.addWidget(ct_group)
        content_panel.addLayout(form_row)

        result_group = QGroupBox("分析结果")
        result_layout = QHBoxLayout()
        result_layout.setSpacing(18)
        result_left = QVBoxLayout()
        self.result_box = QLineEdit()
        self.result_box.setReadOnly(True)
        self.result_box.setPlaceholderText("恶性概率")
        self.risk_label = QLabel("风险等级：未预测")
        self.risk_label.setMinimumHeight(56)
        self.risk_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        result_left.addWidget(self._build_result_card("恶性概率", self.result_box))
        result_left.addWidget(self._build_result_card("", self.risk_label))
        result_right = QVBoxLayout()
        self.status_box = QLabel("当前状态")
        self.status_box.setMinimumHeight(56)
        self.status_box.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.status_box.setStyleSheet(self._result_card_style("#fffdf7", "#ecd9a6", "#8c5b00"))
        self.mode_label = QLabel()
        self.mode_label.setMinimumHeight(56)
        self.mode_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.mode_label.setStyleSheet(self._result_card_style("#fffdf7", "#ecd9a6", "#8c5b00"))
        self.index_box = QLineEdit()
        self.index_box.setReadOnly(True)
        self.index_box.setPlaceholderText("当前记录索引")
        self.index_box.setStyleSheet(self._result_input_style())
        result_right.addWidget(self.status_box)
        result_right.addWidget(self.mode_label)
        result_right.addWidget(self.index_box)
        result_layout.addLayout(result_left, 3)
        result_layout.addLayout(result_right, 2)
        result_group.setLayout(result_layout)
        content_panel.addWidget(result_group)

        action_group = QGroupBox("快捷操作")
        action_layout = QVBoxLayout()
        action_layout.setSpacing(10)
        self.btn_ai = QPushButton("▣ 预测并新增记录")
        self.btn_update = QPushButton("✎ 更新当前记录")
        self.btn_submit = QPushButton("⬇ 导出 Excel")
        self.btn_delete = QPushButton("✕ 删除记录")
        self.btn_clear = QPushButton("＋ 新建记录")
        self.btn_password = QPushButton("🔒 修改密码")
        self.btn_users = QPushButton("👥 用户管理")
        self.btn_logs = QPushButton("📝 操作日志")
        self.btn_exit = QPushButton("↩ 退出")

        action_layout.addWidget(self._build_action_section("当前操作人员"))
        action_layout.addWidget(self._build_operator_card())
        action_layout.addWidget(self._separator())
        action_layout.addWidget(self._build_action_section("其他操作"))
        for btn, style in [
            (self.btn_ai, ("#e9f7ef", "#b8e0c3", "#0f8a55")),
            (self.btn_update, ("#fff6e5", "#f0d7a6", "#a45a00")),
            (self.btn_clear, ("#f6f9fe", "#c7d8ee", "#173a67")),
            (self.btn_delete, ("#fff0f3", "#f1c2cc", "#c42548")),
        ]:
            btn.setMinimumHeight(42)
            btn.setStyleSheet(self._action_button_style(*style))
            action_layout.addWidget(btn)
        action_layout.addWidget(self._separator())
        action_layout.addWidget(self._build_action_section("数据与管理"))
        for btn, style in [
            (self.btn_submit, ("#eef2ff", "#c9d4ff", "#2447c9")),
            (self.btn_logs, ("#eef7ff", "#c7dcf5", "#1f5fa5")),
            (self.btn_users, ("#e9f9fb", "#b9e6ea", "#007c91")),
        ]:
            btn.setMinimumHeight(42)
            btn.setStyleSheet(self._action_button_style(*style))
            action_layout.addWidget(btn)
        action_layout.addWidget(self._separator())
        action_layout.addWidget(self._build_action_section("账号设置"))
        for btn, style in [
            (self.btn_password, ("#f3f0ff", "#d6c8ff", "#6d38db")),
            (self.btn_exit, ("#f6f9fe", "#c7d8ee", "#173a67")),
        ]:
            btn.setMinimumHeight(42)
            btn.setStyleSheet(self._action_button_style(*style))
            action_layout.addWidget(btn)
        action_layout.addStretch(1)
        action_group.setLayout(action_layout)

        action_group.setMaximumWidth(290)
        right_panel.addLayout(content_panel, 7)
        right_panel.addWidget(action_group, 1)
        root.addLayout(left_panel, 4)
        root.addLayout(right_panel, 5)

        self.patient_list_widget.itemClicked.connect(self.on_patient_selected)
        self.visit_list_widget.itemClicked.connect(self.on_visit_selected)
        self.btn_sort_name.clicked.connect(self.set_sort_name)
        self.btn_sort_recent.clicked.connect(self.set_sort_recent)
        self.btn_ai.clicked.connect(lambda: predict_P(self))
        self.btn_update.clicked.connect(lambda: update_current_record(self))
        self.btn_submit.clicked.connect(lambda: export_excel(self))
        self.btn_delete.clicked.connect(lambda: delete_data(self))
        self.btn_up.clicked.connect(lambda: previous_patient(self))
        self.btn_down.clicked.connect(lambda: next_patient(self))
        self.btn_clear.clicked.connect(self.clear_form)
        self.btn_password.clicked.connect(self.open_change_password)
        self.btn_users.clicked.connect(self.open_user_admin)
        self.btn_logs.clicked.connect(self.open_audit_logs)
        self.btn_exit.clicked.connect(self.close)
        self.update_sort_ui()
        self.update_age_from_birthdate()
        self._refresh_operator_card()

    def _build_form(self, layout, fields, target):
        row = 0
        for key, (label_text, widget_type, extra) in fields.items():
            label = QLabel(label_text)
            label.setMinimumHeight(36)
            label.setStyleSheet("background: #e7edf5; padding: 9px 10px; border: 1px solid #eef3f9; border-right: none; font-weight: 900;")
            if widget_type == "line":
                widget = QLineEdit()
            elif widget_type == "date":
                widget = QDateEdit()
                widget.setCalendarPopup(True)
                widget.setDisplayFormat("yyyy-MM-dd")
                widget.setDate(QDate.currentDate().addYears(-30))
            else:
                widget = QComboBox()
                widget.addItems(extra)
            widget.setMinimumHeight(36)
            suffix = None
            if widget_type == "line" and extra:
                suffix = QLabel(extra)
                suffix.setAlignment(Qt.AlignCenter)
                suffix.setMinimumWidth(48)
                suffix.setStyleSheet("background: #e7edf5; padding: 9px 6px; border: 1px solid #eef3f9; border-left: none; font-weight: 900;")
            layout.addWidget(label, row, 0)
            layout.addWidget(widget, row, 1)
            if suffix is not None:
                layout.addWidget(suffix, row, 2)
            target[key] = widget
            row += 1

    def _build_result_card(self, title, child):
        box = QGroupBox()
        box.setStyleSheet("QGroupBox { background: #f8fbff; border: 1px solid #d5e2f3; border-radius: 16px; margin-top: 0; padding-top: 10px; }")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 12, 12, 12)
        if title:
            title_label = QLabel(title)
            title_label.setStyleSheet("color: #40648c; font-weight: 900;")
            layout.addWidget(title_label)
        if isinstance(child, QLabel):
            child.setStyleSheet(self._result_card_style("#ffffff", "#c7d8ee", "#173a67"))
        elif isinstance(child, QLineEdit):
            child.setStyleSheet(self._result_input_style())
        layout.addWidget(child)
        return box

    def _build_action_section(self, text):
        label = QLabel(text)
        label.setStyleSheet("background: #e7edf5; padding: 8px 10px; font-weight: 900; font-size: 15px;")
        return label

    def _build_operator_card(self):
        card = QFrame()
        card.setStyleSheet("QFrame { background: #f8fbff; border: 1px solid #d5e2f3; border-radius: 16px; }")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        self.operator_avatar = QLabel()
        self.operator_avatar.setFixedSize(50, 50)
        self.operator_avatar.setAlignment(Qt.AlignCenter)
        self.operator_avatar.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #4f8ff7, stop:1 #6dc7d8); color: white; border-radius: 25px; font-size: 20px; font-weight: 900;")
        text_col = QVBoxLayout()
        self.operator_name_label = QLabel()
        self.operator_name_label.setObjectName("operatorName")
        self.operator_role_label = QLabel()
        self.operator_role_label.setObjectName("operatorMeta")
        self.operator_hint_label = QLabel("当前登录账号，正在处理病例与系统操作")
        self.operator_hint_label.setObjectName("operatorMeta")
        text_col.addWidget(self.operator_name_label)
        text_col.addWidget(self.operator_role_label)
        text_col.addWidget(self.operator_hint_label)
        layout.addWidget(self.operator_avatar)
        layout.addLayout(text_col, 1)
        return card

    def _separator(self):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #d9e3f1; background: #d9e3f1; min-height: 2px; max-height: 2px;")
        return line

    def _result_input_style(self):
        return "background: #ffffff; border: 1px solid #c7d8ee; border-radius: 14px; padding: 12px 14px; font-weight: 900;"

    def _result_card_style(self, bg, border, text):
        return f"background: {bg}; border: 1px solid {border}; border-radius: 14px; padding: 12px 14px; color: {text}; font-size: 16px; font-weight: 900;"

    def _action_button_style(self, bg, border, text):
        return f"QPushButton {{ background: {bg}; border: 1px solid {border}; color: {text}; border-radius: 12px; font-weight: 900; text-align: left; padding-left: 14px; }} QPushButton:hover {{ border-color: {text}; }}"

    def _role_name(self, role):
        return {"admin": "管理员", "doctor": "医生", "nurse": "护士", "viewer": "访客"}.get(role, role)

    def _refresh_operator_card(self):
        username = self.current_user.get("username", "guest")
        self.operator_avatar.setText((username[:1] or "?").upper())
        self.operator_name_label.setText(username)
        self.operator_role_label.setText(f"身份：{self._role_name(self.current_user.get('role', 'viewer'))}")

    def _set_mode_text(self, mode_text):
        self.mode_label.setText(f"当前模式：{mode_text} | {self._role_name(self.current_user.get('role', 'viewer'))}：{self.current_user.get('username', 'guest')}")

    def validate_inputs(self):
        name = self.clinical_widgets["Name"].text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入患者姓名。")
            return False
        for key, text in [("NoduleLongDiameter(mm)", "结节长径"), ("NoduleShortDiameter(mm)", "结节短径")]:
            value = self.ct_widgets[key].text().strip()
            if not value:
                QMessageBox.warning(self, "提示", f"请输入{text}。")
                return False
            try:
                float(value)
            except ValueError:
                QMessageBox.warning(self, "提示", f"{text}必须为数字。")
                return False
        return True

    def calculate_age_from_birthdate(self, qdate):
        today = QDate.currentDate()
        age = today.year() - qdate.year()
        if (today.month(), today.day()) < (qdate.month(), qdate.day()):
            age -= 1
        return max(age, 0)

    def update_age_from_birthdate(self):
        self.clinical_widgets["Age(year)"].setText(str(self.calculate_age_from_birthdate(self.clinical_widgets["BirthDate"].date())))

    def apply_permissions(self):
        role = self.current_user.get("role", "viewer")
        can_edit = role in ("admin", "doctor")
        self.btn_ai.setEnabled(can_edit)
        self.btn_update.setEnabled(can_edit)
        self.btn_clear.setEnabled(can_edit)
        self.btn_delete.setEnabled(role == "admin")
        self.btn_users.setEnabled(role == "admin")
        self.btn_logs.setEnabled(role == "admin")
        self.status_box.setText("当前状态")
        self._set_mode_text("新建患者数据")
        self._refresh_operator_card()

    def open_change_password(self):
        ChangePasswordDialog(username=self.current_user.get("username", ""), require_old_password=True, parent=self).exec_()

    def open_user_admin(self):
        if self.current_user.get("role") != "admin":
            QMessageBox.warning(self, "提示", "只有管理员可以打开用户管理。")
            return
        UserAdminDialog(self, actor_username=self.current_user.get("username", "system")).exec_()

    def open_audit_logs(self):
        if self.current_user.get("role") != "admin":
            QMessageBox.warning(self, "提示", "只有管理员可以查看操作日志。")
            return
        AuditLogDialog(self).exec_()

    def calculate_prediction(self):
        feature_order = ["Gender", "Age(year)", "SmokingHistory", "PersonalTumorHistory", "FamilyTumorHistory", "Diabetes", "NoduleLocation", "UpperLobe", "Calcification", "Lobulation", "Burr", "Margin", "VacuoleSign", "PleuralIndentationSign", "BronchialAFSign", "VascularConvergenceSign", "NoduleDensity", "NoduleLongDiameter(mm)", "NoduleShortDiameter(mm)"]
        data = {}
        ordered = []
        for key in feature_order:
            widget = self.clinical_widgets.get(key) or self.ct_widgets.get(key)
            value = float(widget.text().strip()) if isinstance(widget, QLineEdit) else self.combo_map[key][widget.currentText()]
            data[key] = value
            ordered.append(value)
        data_np = np.array(ordered, dtype=np.float32).reshape(1, -1)
        data_np = featureGen(data_np).reshape(-1)
        mu = np.array([0.49535160334456774, 11.563914252458863, 0.3949753554198212, 0.31990500105821146, 0.2871734728848376, 0.29216635259998647, 1.485431592711781, 0.4980978141217753, 0.31486512812762263, 0.4999141234629023, 0.4938665645115812, 0.48853331934264005, 0.3993478968245827, 0.4498486848524652, 0.2661078184741064, 0.4238853989602601, 12.006974390221652, 9.191929949269442, 0.7824933694161064, 730.4761536500765, 7.696342696726772, 0.6208360167937529, 0.7184328054760338, 0.6942439537470539, 0.3601744060036674, 0.8240702284299407, 1.0748453352463967])
        sigma = np.array([0.4319794952681388, 56.72870662460568, 0.1934148264984227, 0.11573343848580444, 0.09069400630914827, 0.09424290220820189, 2.864156151419558, 0.5435725552050473, 0.11159305993690852, 0.4907334384858044, 0.4219242902208202, 0.6064668769716088, 0.19913249211356468, 0.2817429022082019, 0.0766955835962145, 0.23481861198738171, 16.899191640378547, 13.504311398982235, 1.72397476340694, 331.2533783643447, 9.829921944006372, 2.3574526813880126, 3.0147870662460567, 3.391758675078864, 0.15319400630914826, 3.473186119873817, 1.2026813880126184]) + 1e-8
        x = torch.tensor(((data_np - mu) / sigma), dtype=torch.float32).unsqueeze(0)
        if self.mlp_model is None:
            self.mlp_model = MLPModel(input_dim=x.shape[2])
            model_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model", "best_model.pth")
            ckpt = torch.load(model_path, map_location="cpu")
            if isinstance(ckpt, dict) and "model_state_dict" in ckpt:
                self.mlp_model.load_state_dict(ckpt["model_state_dict"])
            elif isinstance(ckpt, dict):
                self.mlp_model.load_state_dict(ckpt)
            else:
                self.mlp_model = ckpt
        self.mlp_model.eval()
        with torch.no_grad():
            probs = torch.softmax(self.mlp_model(x), dim=1)[0, 1].item()
        self.result_box.setText(f"{probs:.5f}")
        self.update_risk_label(probs)
        return probs, data

    def update_risk_label(self, prob):
        if prob is None:
            self.risk_label.setText("风险等级：未预测")
            self.risk_label.setStyleSheet(self._result_card_style("#ffffff", "#c7d8ee", "#64748b"))
        elif prob < 0.30:
            self.risk_label.setText("风险等级：低风险")
            self.risk_label.setStyleSheet(self._result_card_style("#eefcf1", "#bfe3ca", "#0f8a55"))
        elif prob < 0.70:
            self.risk_label.setText("风险等级：中风险")
            self.risk_label.setStyleSheet(self._result_card_style("#fff8ec", "#f0d7a6", "#a45a00"))
        else:
            self.risk_label.setText("风险等级：高风险")
            self.risk_label.setStyleSheet(self._result_card_style("#fff1f1", "#f2c5c5", "#c42548"))

    def clear_form(self):
        for widgets in (self.clinical_widgets, self.ct_widgets):
            for widget in widgets.values():
                if isinstance(widget, QLineEdit):
                    widget.clear()
                elif isinstance(widget, QComboBox):
                    widget.setCurrentIndex(0)
                elif isinstance(widget, QDateEdit):
                    widget.setDate(QDate.currentDate().addYears(-30))
        self.update_age_from_birthdate()
        self.result_box.clear()
        self.index_box.clear()
        self.update_risk_label(None)
        self.current_visit_id = None
        self.status_box.setText("当前状态")
        self._set_mode_text("新建患者数据")
        self.visit_list_widget.clearSelection()

    def set_sort_name(self):
        self.patient_sort_mode = "name"
        self.update_sort_ui()
        self.status_box.setText("按姓名浏览患者")
        self.load_patient_list(self.current_patient_id, self.current_visit_id)

    def set_sort_recent(self):
        self.patient_sort_mode = "recent"
        self.update_sort_ui()
        self.status_box.setText("按最近就诊浏览患者")
        self.load_patient_list(self.current_patient_id, self.current_visit_id)

    def update_sort_ui(self):
        normal = "QPushButton { background: white; color: #173a67; border: 1px solid #c7d8ee; border-radius: 12px; font-weight: 900; }"
        active = "QPushButton { background: #3e7bdd; color: white; border: 1px solid #3e7bdd; border-radius: 12px; font-weight: 900; }"
        self.btn_sort_name.setStyleSheet(active if self.patient_sort_mode == "name" else normal)
        self.btn_sort_recent.setStyleSheet(active if self.patient_sort_mode == "recent" else normal)

    def _set_combo_by_value(self, key, value, widget):
        if value is not None:
            text = self.reverse_combo_map.get(key, {}).get(int(value))
            if text:
                widget.setCurrentText(text)

    def resolve_patient_id(self):
        return PatientService.resolve_patient(
            self.clinical_widgets["Name"].text().strip(),
            self.combo_map["Gender"][self.clinical_widgets["Gender"].currentText()],
            self.current_patient_id,
            self,
            self.clinical_widgets["BirthDate"].date().toString("yyyy-MM-dd"),
            self.clinical_widgets["MedicalRecordNo"].text().strip(),
        )

    def load_patient_list(self, patient_id=None, visit_id=None):
        self.patient_rows = PatientService.get_sorted_patients(self.patient_sort_mode)
        self.filter_patient_list()
        if not self.filtered_patients:
            self.current_patient_id = None
            self.current_visit_id = None
            self.visit_rows = []
            self.visit_list_widget.clear()
            self.clear_form()
            return
        if patient_id is None:
            self.current_patient_id = None
            self.current_visit_id = None
            self.visit_rows = []
            self.patient_list_widget.clearSelection()
            self.visit_list_widget.clear()
            self.clear_form()
            return
        for idx, row in enumerate(self.filtered_patients):
            if row[0] == patient_id:
                self.patient_list_widget.setCurrentRow(idx)
                self.on_patient_selected(None)
                if visit_id is not None:
                    for vidx, visit in enumerate(self.visit_rows):
                        if visit[0] == visit_id:
                            self.visit_list_widget.setCurrentRow(vidx)
                            self.on_visit_selected(None)
                            break
                return
        self.clear_form()

    def filter_patient_list(self):
        keyword = self.search_input.text().strip().lower()
        self.patient_list_widget.clear()
        self.filtered_patients = []
        for row in self.patient_rows:
            name = row[1] or ""
            mrn = str(row[6] or "")
            if keyword and keyword not in name.lower() and keyword not in mrn.lower():
                continue
            self.filtered_patients.append(row)
            last_prob = row[5]
            risk_text = "未预测" if last_prob is None else ("低风险" if last_prob < 0.3 else ("中风险" if last_prob < 0.7 else "高风险"))
            item = QListWidgetItem(f"{name} ({row[6] or '未填写病案号'})\n{row[3] or 0}次 | {row[4] or '暂无记录'} | {risk_text}")
            if last_prob is not None:
                item.setForeground(QColor("#16a34a" if last_prob < 0.3 else "#d97706" if last_prob < 0.7 else "#dc2626"))
            self.patient_list_widget.addItem(item)
        if not self.filtered_patients:
            self.visit_list_widget.clear()
            self.current_patient_id = None
            self.clear_form()
        elif self.current_patient_id is None:
            self._set_mode_text("选择患者或新建数据")

    def on_patient_selected(self, item):
        row = self.patient_list_widget.currentRow()
        if row < 0 or row >= len(self.filtered_patients):
            return
        self.current_patient_id = self.filtered_patients[row][0]
        self.visit_rows = PatientRepository.get_visits_by_patient(self.current_patient_id)
        self.status_box.setText("已选择患者，正在查看历史记录")
        self._set_mode_text("查看历史记录")
        self.visit_list_widget.clear()
        for visit in self.visit_rows:
            self.visit_list_widget.addItem(f"{visit[3] or ''} | {'未预测' if visit[2] is None else f'风险 {visit[2]:.5f}'}")
        if self.visit_rows:
            self.visit_list_widget.setCurrentRow(0)
            self.on_visit_selected(None)
        else:
            self.index_box.setText("")

    def on_visit_selected(self, item):
        row = self.visit_list_widget.currentRow()
        if row < 0 or row >= len(self.visit_rows):
            return
        self.current_visit_id = self.visit_rows[row][0]
        data = PatientRepository.get_visit_detail(self.current_visit_id)
        if not data:
            return
        self.clinical_widgets["Name"].setText(str(data[0] or ""))
        self._set_combo_by_value("Gender", data[1], self.clinical_widgets["Gender"])
        patient = PatientRepository.get_by_id(self.current_patient_id)
        if patient:
            self.clinical_widgets["MedicalRecordNo"].setText(str(patient[4] or ""))
            if patient[3]:
                qdate = QDate.fromString(str(patient[3]), "yyyy-MM-dd")
                if qdate.isValid():
                    self.clinical_widgets["BirthDate"].blockSignals(True)
                    self.clinical_widgets["BirthDate"].setDate(qdate)
                    self.clinical_widgets["BirthDate"].blockSignals(False)
                    self.update_age_from_birthdate()
        self.clinical_widgets["Age(year)"].setText(str(data[3] or ""))
        self._set_combo_by_value("SmokingHistory", data[4], self.clinical_widgets["SmokingHistory"])
        self._set_combo_by_value("PersonalTumorHistory", data[5], self.clinical_widgets["PersonalTumorHistory"])
        self._set_combo_by_value("FamilyTumorHistory", data[6], self.clinical_widgets["FamilyTumorHistory"])
        self._set_combo_by_value("Diabetes", data[7], self.clinical_widgets["Diabetes"])
        self.ct_widgets["NoduleLongDiameter(mm)"].setText(str(data[8] or ""))
        self.ct_widgets["NoduleShortDiameter(mm)"].setText(str(data[9] or ""))
        self._set_combo_by_value("NoduleLocation", data[10], self.ct_widgets["NoduleLocation"])
        self._set_combo_by_value("UpperLobe", data[11], self.ct_widgets["UpperLobe"])
        self._set_combo_by_value("Calcification", data[12], self.ct_widgets["Calcification"])
        self._set_combo_by_value("Lobulation", data[13], self.ct_widgets["Lobulation"])
        self._set_combo_by_value("Burr", data[14], self.ct_widgets["Burr"])
        self._set_combo_by_value("Margin", data[15], self.ct_widgets["Margin"])
        self._set_combo_by_value("VacuoleSign", data[16], self.ct_widgets["VacuoleSign"])
        self._set_combo_by_value("PleuralIndentationSign", data[17], self.ct_widgets["PleuralIndentationSign"])
        self._set_combo_by_value("BronchialAFSign", data[18], self.ct_widgets["BronchialAFSign"])
        self._set_combo_by_value("VascularConvergenceSign", data[19], self.ct_widgets["VascularConvergenceSign"])
        self._set_combo_by_value("NoduleDensity", data[20], self.ct_widgets["NoduleDensity"])
        prob = data[21]
        self.result_box.setText("" if prob is None else f"{prob:.5f}")
        self.update_risk_label(prob)
        self.status_box.setText("已加载历史记录")
        self.index_box.setText(f"患者 ID：{self.current_patient_id}  就诊 ID：{self.current_visit_id}")
        self._set_mode_text("编辑当前历史记录")

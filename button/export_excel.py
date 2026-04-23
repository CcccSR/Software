"""Export patient visits from SQLite into an Excel workbook."""


def export_excel(self):
    """Read visit data, convert coded fields to labels, and write an xlsx file."""
    conn = None
    try:
        import pandas as pd
        from PyQt5.QtWidgets import QFileDialog, QMessageBox

        from ui.db_manager import get_conn, log_action

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存 Excel 文件",
            "patient_visit_data.xlsx",
            "Excel Files (*.xlsx)",
        )
        if not file_path:
            return

        conn = get_conn()
        df = pd.read_sql_query(
            """
            SELECT
                pm.id AS patient_id,
                pm.medical_record_no,
                pm.name,
                pm.gender,
                pm.birth_date,
                pv.id AS visit_id,
                pv.operator_username,
                pv.age,
                pv.smoking,
                pv.personal_tumor,
                pv.family_tumor,
                pv.diabetes,
                pv.nodule_long,
                pv.nodule_short,
                pv.location,
                pv.upper_lobe,
                pv.calcification,
                pv.lobulation,
                pv.burr,
                pv.margin,
                pv.vacuole,
                pv.pleural,
                pv.bronchial,
                pv.vascular,
                pv.density,
                pv.malignancy_prob,
                pv.created_at
            FROM patient_visit pv
            JOIN patient_master pm ON pm.id = pv.patient_id
            ORDER BY pm.id ASC, pv.created_at DESC, pv.id DESC
            """,
            conn,
        )

        if df.empty:
            QMessageBox.warning(self, "提示", "数据库中没有数据。")
            return

        gender_map = {0: "女", 1: "男"}
        yn_map = {0: "否", 1: "是"}
        density_map = {1: "实性", 2: "部分实性", 3: "磨玻璃"}
        location_map = {1: "右上", 2: "右中", 3: "右下", 4: "左上", 5: "左下"}

        df["性别"] = df["gender"].map(gender_map).fillna("")
        df["吸烟史"] = df["smoking"].map(yn_map).fillna("")
        df["个人肿瘤史"] = df["personal_tumor"].map(yn_map).fillna("")
        df["家族肿瘤史"] = df["family_tumor"].map(yn_map).fillna("")
        df["糖尿病"] = df["diabetes"].map(yn_map).fillna("")
        df["位置"] = df["location"].map(location_map).fillna("")
        df["上叶"] = df["upper_lobe"].map(yn_map).fillna("")
        df["钙化"] = df["calcification"].map(yn_map).fillna("")
        df["分叶"] = df["lobulation"].map(yn_map).fillna("")
        df["毛刺"] = df["burr"].map(yn_map).fillna("")
        df["边界"] = df["margin"].map({0: "清晰", 1: "不清晰"}).fillna("")
        df["空泡征"] = df["vacuole"].map(yn_map).fillna("")
        df["胸膜牵拉征"] = df["pleural"].map(yn_map).fillna("")
        df["支气管充气征"] = df["bronchial"].map(yn_map).fillna("")
        df["血管集束征"] = df["vascular"].map(yn_map).fillna("")
        df["密度"] = df["density"].map(density_map).fillna("")
        df["风险等级"] = df["malignancy_prob"].apply(
            lambda x: "高风险" if x >= 0.7 else ("中风险" if x >= 0.3 else "低风险")
        )
        df["导出人"] = getattr(self, "current_user", {}).get("username", "unknown")
        df["导出时间"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")

        export_cols = [
            "导出时间", "导出人", "patient_id", "medical_record_no", "name", "性别", "birth_date",
            "visit_id", "operator_username", "age", "吸烟史", "个人肿瘤史", "家族肿瘤史", "糖尿病",
            "nodule_long", "nodule_short", "位置", "上叶", "钙化", "分叶", "毛刺", "边界",
            "空泡征", "胸膜牵拉征", "支气管充气征", "血管集束征", "密度", "malignancy_prob", "风险等级", "created_at",
        ]
        df = df[export_cols].rename(
            columns={
                "patient_id": "患者ID",
                "medical_record_no": "病案号",
                "name": "姓名",
                "birth_date": "出生日期",
                "visit_id": "就诊ID",
                "operator_username": "操作医生",
                "age": "年龄",
                "nodule_long": "结节长径",
                "nodule_short": "结节短径",
                "malignancy_prob": "恶性概率",
                "created_at": "记录时间",
            }
        )

        df.to_excel(file_path, index=False)
        try:
            log_action(
                getattr(self, "current_user", {}).get("username", "unknown"),
                "export_excel",
                file_path,
                "export",
                file_path,
            )
        except Exception:
            pass
        QMessageBox.information(self, "成功", "导出成功。")
    except Exception as e:
        from PyQt5.QtWidgets import QMessageBox

        QMessageBox.critical(self, "错误", str(e))
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

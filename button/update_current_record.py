"""Update the currently selected visit with new form values."""

from PyQt5.QtWidgets import QMessageBox

from ui.db_manager import get_conn, log_action


def update_current_record(self):
    """Re-run prediction and overwrite the selected visit record."""
    conn = None
    try:
        if not self.current_visit_id:
            QMessageBox.warning(self, "提示", "请先在左侧选择一条就诊记录，再执行更新。")
            return

        reply = QMessageBox.question(
            self,
            "确认更新",
            "确定要更新当前就诊记录吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        if not self.validate_inputs():
            return

        probs, data = self.calculate_prediction()
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE patient_visit
            SET operator_username=?, age=?, smoking=?, personal_tumor=?, family_tumor=?, diabetes=?,
                nodule_long=?, nodule_short=?, location=?, upper_lobe=?, calcification=?,
                lobulation=?, burr=?, margin=?, vacuole=?, pleural=?, bronchial=?,
                vascular=?, density=?, malignancy_prob=?
            WHERE id=?
            """,
            (
                getattr(self, "current_user", {}).get("username", "unknown"),
                data["Age(year)"], data["SmokingHistory"], data["PersonalTumorHistory"],
                data["FamilyTumorHistory"], data["Diabetes"], data["NoduleLongDiameter(mm)"],
                data["NoduleShortDiameter(mm)"], data["NoduleLocation"], data["UpperLobe"],
                data["Calcification"], data["Lobulation"], data["Burr"], data["Margin"],
                data["VacuoleSign"], data["PleuralIndentationSign"], data["BronchialAFSign"],
                data["VascularConvergenceSign"], data["NoduleDensity"], probs, self.current_visit_id,
            ),
        )

        if self.current_patient_id:
            birth_date = self.clinical_widgets["BirthDate"].date().toString("yyyy-MM-dd")
            medical_record_no = self.clinical_widgets["MedicalRecordNo"].text().strip()
            cur.execute(
                """
                UPDATE patient_master
                SET name=?, gender=?, birth_date=?, medical_record_no=COALESCE(NULLIF(?, ''), medical_record_no)
                WHERE id=?
                """,
                (
                    self.clinical_widgets["Name"].text().strip(),
                    data["Gender"],
                    birth_date,
                    medical_record_no,
                    self.current_patient_id,
                ),
            )

        conn.commit()
        try:
            log_action(
                getattr(self, "current_user", {}).get("username", "unknown"),
                "update_visit",
                f"patient_id={self.current_patient_id}, visit_id={self.current_visit_id}",
                "visit",
                self.current_visit_id,
            )
        except Exception:
            pass

        self.result_box.setText(f"{probs:.5f}")
        self.update_risk_label(probs)
        self.load_patient_list(patient_id=self.current_patient_id, visit_id=self.current_visit_id)
        QMessageBox.information(self, "提示", "当前就诊记录已更新。")
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        QMessageBox.critical(self, "错误", str(e))
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

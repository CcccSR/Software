"""Create a new visit record from the current form and model output."""

from PyQt5.QtWidgets import QMessageBox

from ui.db_manager import get_conn, log_action


def predict_P(self):
    """Validate input, run prediction, and persist a new visit record."""
    conn = None
    try:
        if not self.validate_inputs():
            return

        patient_id = self.resolve_patient_id()
        probs, data = self.calculate_prediction()

        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO patient_visit (
                patient_id, operator_username, age, smoking, personal_tumor, family_tumor, diabetes,
                nodule_long, nodule_short, location, upper_lobe, calcification,
                lobulation, burr, margin, vacuole, pleural, bronchial, vascular,
                density, malignancy_prob
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                getattr(self, "current_user", {}).get("username", "unknown"),
                data["Age(year)"],
                data["SmokingHistory"],
                data["PersonalTumorHistory"],
                data["FamilyTumorHistory"],
                data["Diabetes"],
                data["NoduleLongDiameter(mm)"],
                data["NoduleShortDiameter(mm)"],
                data["NoduleLocation"],
                data["UpperLobe"],
                data["Calcification"],
                data["Lobulation"],
                data["Burr"],
                data["Margin"],
                data["VacuoleSign"],
                data["PleuralIndentationSign"],
                data["BronchialAFSign"],
                data["VascularConvergenceSign"],
                data["NoduleDensity"],
                probs,
            ),
        )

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
                patient_id,
            ),
        )

        conn.commit()
        new_visit_id = cur.lastrowid
        try:
            log_action(
                getattr(self, "current_user", {}).get("username", "unknown"),
                "create_visit",
                f"patient_id={patient_id}, visit_id={new_visit_id}",
                "visit",
                new_visit_id,
            )
        except Exception:
            pass

        self.current_patient_id = patient_id
        self.current_visit_id = new_visit_id
        self.load_patient_list(patient_id=patient_id, visit_id=new_visit_id)
        QMessageBox.information(self, "提示", "已新增一条就诊记录。")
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

"""Delete the currently selected visit record from the main form."""

from PyQt5.QtWidgets import QMessageBox

from ui.db_manager import get_conn, log_action


def delete_data(self):
    """Delete the selected visit and remove the patient if no visits remain."""
    try:
        if not self.visit_rows:
            QMessageBox.warning(self, "提示", "当前没有可删除的就诊记录。")
            return

        visit_row = self.visit_list_widget.currentRow()
        if visit_row < 0:
            QMessageBox.warning(self, "提示", "请先选择一条就诊记录。")
            return

        visit_id = self.visit_rows[visit_row][0]
        reply = QMessageBox.question(
            self,
            "确认删除",
            "删除后无法恢复，确定要删除当前就诊记录吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        conn = None
        try:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("DELETE FROM patient_visit WHERE id=?", (visit_id,))
            cur.execute("SELECT COUNT(*) FROM patient_visit WHERE patient_id=?", (self.current_patient_id,))
            remain = cur.fetchone()[0]

            if remain == 0:
                cur.execute("DELETE FROM patient_master WHERE id=?", (self.current_patient_id,))
                current_patient_id = None
            else:
                current_patient_id = self.current_patient_id

            conn.commit()
        except Exception:
            if conn is not None:
                try:
                    conn.rollback()
                except Exception:
                    pass
            raise
        finally:
            if conn is not None:
                conn.close()

        try:
            log_action(
                getattr(self, "current_user", {}).get("username", "unknown"),
                "delete_visit",
                f"patient_id={self.current_patient_id}, visit_id={visit_id}",
                "visit",
                visit_id,
            )
        except Exception:
            pass

        self.load_patient_list(patient_id=current_patient_id)
        QMessageBox.information(self, "成功", "删除成功。")
    except Exception as e:
        QMessageBox.critical(self, "错误", str(e))

"""Helpers for navigating to the next visit in the current patient list."""

from PyQt5.QtWidgets import QMessageBox


def next_patient(self):
    """Select the next visit row, wrapping around at the end."""
    try:
        if not self.visit_rows:
            QMessageBox.warning(self, "提示", "当前患者没有历史就诊记录。")
            return

        current_row = self.visit_list_widget.currentRow()
        if current_row < 0:
            current_row = 0
        else:
            current_row = (current_row + 1) % len(self.visit_rows)

        self.visit_list_widget.setCurrentRow(current_row)
        self.on_visit_selected(None)
    except Exception as e:
        QMessageBox.critical(self, "错误", str(e))

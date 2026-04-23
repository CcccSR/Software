"""????????

?????
- ???????????????????????????????
"""

from PyQt5.QtWidgets import QDialog

from .patient_repository import PatientRepository


class PatientService:
    """????????

    ?????
    - ????????????????????????
    """

    @staticmethod
    def resolve_patient(
        name,
        gender,
        current_patient_id,
        parent_widget,
        birth_date=None,
        medical_record_no=None,
    ):
        """??????????? ID?

        ?????
        - ???????????
        """
        # ????????????????????????????
        if current_patient_id:
            current = PatientRepository.get_by_id(current_patient_id)
            if current and current[1] == name:
                return current_patient_id

        if medical_record_no:
            matched = PatientRepository.find_patient_by_medical_record_no(medical_record_no)
            if matched:
                matched_name = (matched[1] or "").strip()
                matched_birth_date = matched[3]
                incoming_name = (name or "").strip()
                birth_matches = (
                    not birth_date
                    or not matched_birth_date
                    or str(matched_birth_date) == str(birth_date)
                )
                if matched_name == incoming_name and birth_matches:
                    return matched[0]
                raise ValueError("????????????????????????????")

        same_name_patients = PatientRepository.find_same_name_patients(name)

        if not same_name_patients:
            return PatientRepository.create_patient(name, gender, birth_date, medical_record_no)

        from ui.ui import PatientSelectDialog

        dialog = PatientSelectDialog(same_name_patients, parent_widget)
        result = dialog.exec_()

        if result == 2:
            return PatientRepository.create_patient(name, gender, birth_date, medical_record_no)
        if result == QDialog.Accepted and dialog.selected_patient_id:
            return dialog.selected_patient_id

        raise Exception("??????")

    @staticmethod
    def get_sorted_patients(sort_mode="name"):
        """????????????????

        ?????
        - ?????????????
        """
        rows = PatientRepository.get_all_patients()
        if sort_mode == "name":
            rows.sort(key=lambda x: (x[1] or "", x[0]))
        else:
            rows.sort(key=lambda x: x[4] or "", reverse=True)
        return rows

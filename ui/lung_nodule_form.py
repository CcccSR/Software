"""Legacy helpers kept for compatibility with older imports.

The real form implementation lives in ``ui/ui.py``. This file only exposes
small wrapper helpers so any stale imports do not crash at import time.
"""

from Patients import PatientRepository, PatientService


def resolve_patient_id(form):
    """Resolve the current form input into a patient id."""
    name = form.clinical_widgets["Name"].text().strip()
    gender = form.combo_map["Gender"][form.clinical_widgets["Gender"].currentText()]
    birth_date = form.clinical_widgets["BirthDate"].date().toString("yyyy-MM-dd")
    medical_record_no = form.clinical_widgets["MedicalRecordNo"].text().strip()
    return PatientService.resolve_patient(
        name,
        gender,
        form.current_patient_id,
        form,
        birth_date,
        medical_record_no,
    )


def load_patient_list(form):
    """Refresh the patient list using the current sort mode."""
    form.patient_rows = PatientService.get_sorted_patients(form.patient_sort_mode)
    form.filter_patient_list()


def get_visit_rows(form):
    """Return visit rows for the currently selected patient."""
    return PatientRepository.get_visits_by_patient(form.current_patient_id)


def get_visit_detail(form):
    """Return the full detail for the currently selected visit."""
    return PatientRepository.get_visit_detail(form.current_visit_id)

"""????????

?????
- ?????? patient_master / patient_visit ????
- ??? PatientService ?????????????
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ui.db_manager import get_conn


class PatientRepository:
    """????????

    ?????
    - ????????????????
    """

    @staticmethod
    def get_all_patients():
        """???????????????

        ?????
        - ???????????????
        """
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT pm.id, pm.name, pm.gender, COUNT(pv.id) AS visit_count,
                   MAX(pv.created_at) AS last_visit,
                   (SELECT malignancy_prob FROM patient_visit pv2
                    WHERE pv2.patient_id = pm.id
                    ORDER BY created_at DESC, id DESC LIMIT 1) AS last_prob,
                   pm.medical_record_no
            FROM patient_master pm LEFT JOIN patient_visit pv ON pv.patient_id = pm.id
            GROUP BY pm.id, pm.name, pm.gender, pm.medical_record_no
        """)
        rows = cur.fetchall()
        conn.close()
        return rows

    @staticmethod
    def get_by_id(patient_id):
        """??? ID ?????????

        ?????
        - ??????
        - ???????
        """
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, gender, birth_date, medical_record_no FROM patient_master WHERE id=?",
            (patient_id,),
        )
        row = cur.fetchone()
        conn.close()
        return row

    @staticmethod
    def create_patient(name, gender, birth_date=None, medical_record_no=None):
        """????????

        ?????
        - ???????????????????????
        """
        conn = get_conn()
        cur = conn.cursor()
        record_no_value = medical_record_no or None
        cur.execute(
            "INSERT INTO patient_master (name, gender, birth_date, medical_record_no) VALUES (?, ?, ?, ?)",
            (name, gender, birth_date, record_no_value),
        )
        patient_id = cur.lastrowid
        if not record_no_value:
            auto_no = f"MR{patient_id:06d}"
            cur.execute(
                "UPDATE patient_master SET medical_record_no=? WHERE id=?",
                (auto_no, patient_id),
            )
        conn.commit()
        conn.close()
        return patient_id

    @staticmethod
    def find_same_name_patients(name):
        """?????????

        ?????
        - PatientService.resolve_patient() ?????????
        """
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT pm.id, pm.name, pm.gender, pm.birth_date, COUNT(pv.id) AS visit_count,
                   MAX(pv.created_at) AS last_visit,
                   (SELECT malignancy_prob FROM patient_visit pv2
                    WHERE pv2.patient_id = pm.id
                    ORDER BY created_at DESC, id DESC LIMIT 1) AS last_prob,
                   pm.medical_record_no
            FROM patient_master pm LEFT JOIN patient_visit pv ON pv.patient_id = pm.id
            WHERE pm.name=?
            GROUP BY pm.id, pm.name, pm.gender, pm.birth_date, pm.medical_record_no
            ORDER BY pm.id ASC
        """, (name,))
        rows = cur.fetchall()
        conn.close()
        return [
            {
                "id": r[0],
                "name": r[1],
                "gender": r[2],
                "birth_date": r[3],
                "visit_count": r[4],
                "last_visit": r[5],
                "last_prob": r[6],
                "medical_record_no": r[7],
            }
            for r in rows
        ]

    @staticmethod
    def find_patient_by_medical_record_no(medical_record_no):
        """?????????

        ?????
        - PatientService.resolve_patient() ??????????
        """
        if not medical_record_no:
            return None
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, gender, birth_date, medical_record_no FROM patient_master WHERE medical_record_no=?",
            (medical_record_no,),
        )
        row = cur.fetchone()
        conn.close()
        return row

    @staticmethod
    def get_visits_by_patient(patient_id):
        """????????????????

        ?????
        - ?????????????????
        """
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, age, malignancy_prob, created_at FROM patient_visit WHERE patient_id=? ORDER BY created_at DESC, id DESC",
            (patient_id,),
        )
        rows = cur.fetchall()
        conn.close()
        return rows

    @staticmethod
    def get_visit_detail(visit_id):
        """??????????????

        ?????
        - ???????????????
        """
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT pm.name, pm.gender, pv.id, pv.age, pv.smoking,
                   pv.personal_tumor, pv.family_tumor, pv.diabetes,
                   pv.nodule_long, pv.nodule_short, pv.location,
                   pv.upper_lobe, pv.calcification, pv.lobulation,
                   pv.burr, pv.margin, pv.vacuole, pv.pleural,
                   pv.bronchial, pv.vascular, pv.density, pv.malignancy_prob
            FROM patient_visit pv JOIN patient_master pm ON pm.id = pv.patient_id
            WHERE pv.id=?
        """, (visit_id,))
        data = cur.fetchone()
        conn.close()
        return data

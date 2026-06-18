import json
import os
from typing import Optional


DOCTORS_FILE = os.environ.get(
    "DOCTORS_JSON_PATH",
    os.path.join(os.path.dirname(__file__), "../../../data/doctors.json")
)


class DoctorLoader:
    _cache: list = []

    def __init__(self, filepath: str = DOCTORS_FILE):
        self.filepath = os.path.abspath(filepath)

    def load(self) -> list:
        with open(self.filepath, "r", encoding="utf-8") as f:
            DoctorLoader._cache = json.load(f)
        return DoctorLoader._cache

    def get_all_doctors(self) -> list:
        if not DoctorLoader._cache:
            self.load()
        return DoctorLoader._cache

    def get_doctor_by_id(self, doctor_id: str) -> Optional[dict]:
        doctors = self.get_all_doctors()
        for doctor in doctors:
            if doctor["id"] == doctor_id:
                return doctor
        return None

    def get_doctors_by_specialization(self, specialization: str) -> list:
        doctors = self.get_all_doctors()
        return [d for d in doctors if d["specialization"] == specialization]

    def reload(self) -> list:
        DoctorLoader._cache = []
        return self.load()

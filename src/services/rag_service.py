import os
from typing import Optional
from database.mongodb import MongoDB
from utils.json_loader import DoctorLoader


SYMPTOM_SPECIALIZATION_MAP = {
    "دل": "امراض قلب",
    "سینہ": "امراض قلب",
    "بچہ": "امراض اطفال",
    "بچے": "امراض اطفال",
    "بخار": "جنرل فزیشن",
    "کھانسی": "جنرل فزیشن",
    "جلد": "امراض جلد",
    "خارش": "امراض جلد",
    "ہڈی": "ہڈیوں کے امراض",
    "جوڑ": "ہڈیوں کے امراض",
    "heart": "امراض قلب",
    "child": "امراض اطفال",
    "fever": "جنرل فزیشن",
    "skin": "امراض جلد",
    "bone": "ہڈیوں کے امراض",
    "joint": "ہڈیوں کے امراض",
}


class RAGService:
    def __init__(self):
        self.db = MongoDB()
        self.doctor_loader = DoctorLoader()

    async def find_relevant_doctor(self, symptoms: str) -> Optional[dict]:
        symptoms_lower = symptoms.lower()
        target_specialization = None

        for keyword, specialization in SYMPTOM_SPECIALIZATION_MAP.items():
            if keyword in symptoms_lower:
                target_specialization = specialization
                break

        doctors = self.doctor_loader.get_all_doctors()

        if target_specialization:
            for doctor in doctors:
                if doctor["specialization"] == target_specialization:
                    return doctor

        return doctors[0] if doctors else None

    async def get_doctor_context(self, doctor_id: str) -> Optional[dict]:
        doctors = self.doctor_loader.get_all_doctors()
        for doctor in doctors:
            if doctor["id"] == doctor_id:
                return doctor
        return None

    async def search_appointments(self, query: dict) -> list:
        return await self.db.find_appointments(query)

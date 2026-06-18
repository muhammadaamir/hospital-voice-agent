from typing import Optional
from database.mongodb import MongoDB


class SlotManager:
    def __init__(self):
        self.db = MongoDB()
        self._booked: dict = {}

    def _cache_key(self, doctor_id: str, day: str) -> str:
        return f"{doctor_id}:{day}"

    async def _load_booked_slots(self, doctor_id: str, day: str) -> set:
        key = self._cache_key(doctor_id, day)
        if key not in self._booked:
            booked = await self.db.get_booked_slots(doctor_id, day)
            self._booked[key] = set(booked)
        return self._booked[key]

    def find_available_slot(
        self,
        doctor: Optional[dict],
        preferred_day: Optional[str] = None,
        preferred_time: Optional[str] = None,
    ) -> Optional[dict]:
        if not doctor:
            return None

        available_days = doctor.get("available_days", [])
        available_slots = doctor.get("available_slots", [])

        days_to_check = []
        if preferred_day and preferred_day in available_days:
            days_to_check = [preferred_day] + [d for d in available_days if d != preferred_day]
        else:
            days_to_check = available_days

        for day in days_to_check:
            key = self._cache_key(doctor["id"], day)
            booked = self._booked.get(key, set())

            if preferred_time and preferred_time in available_slots and preferred_time not in booked:
                return {"day": day, "time": preferred_time}

            for slot in available_slots:
                if slot not in booked:
                    return {"day": day, "time": slot}

        return None

    def mark_slot_booked(self, doctor: Optional[dict], slot: Optional[dict]):
        if not doctor or not slot:
            return
        key = self._cache_key(doctor["id"], slot["day"])
        if key not in self._booked:
            self._booked[key] = set()
        self._booked[key].add(slot["time"])

    def invalidate_cache(self, doctor_id: str, day: str):
        key = self._cache_key(doctor_id, day)
        self._booked.pop(key, None)

    async def get_all_available_slots(self, doctor: dict) -> dict:
        result = {}
        for day in doctor.get("available_days", []):
            booked = await self._load_booked_slots(doctor["id"], day)
            available = [s for s in doctor.get("available_slots", []) if s not in booked]
            if available:
                result[day] = available
        return result

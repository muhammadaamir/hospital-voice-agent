import os
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient


class MongoDB:
    _instance = None
    _async_client = None
    _sync_client = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
            db_name = os.environ.get("MONGODB_DB", "patelhospital")
            cls._async_client = AsyncIOMotorClient(uri)
            cls._sync_client = MongoClient(uri)
            cls._instance.db = cls._async_client[db_name]
            cls._instance.sync_db = cls._sync_client[db_name]
        return cls._instance

    async def save_appointment(self, appointment: dict) -> str:
        result = await self.db.appointments.insert_one(appointment)
        return str(result.inserted_id)

    async def find_appointments(self, query: dict) -> list:
        cursor = self.db.appointments.find(query, {"_id": 0})
        return await cursor.to_list(length=100)

    async def get_appointment_by_ref(self, ref_no: str) -> dict | None:
        return await self.db.appointments.find_one(
            {"ref_no": ref_no}, {"_id": 0}
        )

    async def cancel_appointment(self, ref_no: str) -> bool:
        result = await self.db.appointments.update_one(
            {"ref_no": ref_no},
            {"$set": {"status": "cancelled"}}
        )
        return result.modified_count > 0

    async def get_booked_slots(self, doctor_id: str, day: str) -> list:
        cursor = self.db.appointments.find(
            {"doctor_id": doctor_id, "day": day, "status": {"$ne": "cancelled"}},
            {"time": 1, "_id": 0}
        )
        docs = await cursor.to_list(length=100)
        return [doc["time"] for doc in docs]

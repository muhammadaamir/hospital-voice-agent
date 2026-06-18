from typing import Optional
from .intent import detect_intent, Intent, extract_phone_number, extract_time_preference
from .urdu_prompts import (
    GREETING, ASK_NAME, ASK_PHONE, ASK_SYMPTOMS, ASK_PREFERRED_TIME,
    APPOINTMENT_CONFIRM, NO_SLOTS_AVAILABLE, DOCTOR_NOT_FOUND,
    FAREWELL, ERROR_RESPONSE, DOCTOR_LIST_INTRO
)
from services.llm_service import GeminiService
from services.rag_service import RAGService
from database.mongodb import MongoDB
from utils.slot_manager import SlotManager
import uuid


class ConversationState:
    def __init__(self):
        self.step = "greeting"
        self.patient_name: Optional[str] = None
        self.patient_phone: Optional[str] = None
        self.symptoms: Optional[str] = None
        self.preferred_day: Optional[str] = None
        self.preferred_time: Optional[str] = None
        self.selected_doctor: Optional[dict] = None
        self.selected_slot: Optional[str] = None


class UrduHealthcareAgent:
    def __init__(self):
        self.sessions: dict[str, ConversationState] = {}
        self.llm = GeminiService()
        self.rag = RAGService()
        self.db = MongoDB()
        self.slot_manager = SlotManager()

    def _get_or_create_session(self, session_id: str) -> ConversationState:
        if session_id not in self.sessions:
            self.sessions[session_id] = ConversationState()
        return self.sessions[session_id]

    async def process_message(self, text: str, session_id: str) -> str:
        state = self._get_or_create_session(session_id)
        intent = detect_intent(text)

        if intent == Intent.FAREWELL:
            del self.sessions[session_id]
            return FAREWELL

        if intent == Intent.GREETING and state.step == "greeting":
            state.step = "ask_name"
            return f"{GREETING}\n{ASK_NAME}"

        if state.step == "ask_name" or (state.step != "greeting" and not state.patient_name):
            state.patient_name = text.strip()
            state.step = "ask_phone"
            return f"شکریہ {state.patient_name}!\n{ASK_PHONE}"

        if state.step == "ask_phone":
            phone = extract_phone_number(text)
            if phone:
                state.patient_phone = phone
                state.step = "ask_symptoms"
                return ASK_SYMPTOMS
            return "براہ کرم درست فون نمبر بتائیں (مثلاً: 03001234567)"

        if state.step == "ask_symptoms":
            state.symptoms = text.strip()
            doctor = await self.rag.find_relevant_doctor(state.symptoms)
            if doctor:
                state.selected_doctor = doctor
                state.step = "ask_time"
                return (
                    f"آپ کی علامات کے مطابق {doctor['name']} ({doctor['specialization']}) "
                    f"مناسب ہیں۔\n{ASK_PREFERRED_TIME}"
                )
            state.step = "ask_time"
            return f"{DOCTOR_NOT_FOUND}\n{ASK_PREFERRED_TIME}"

        if state.step == "ask_time":
            time_pref = extract_time_preference(text)
            if time_pref:
                state.preferred_day = time_pref.get("day")
                state.preferred_time = time_pref.get("time")

            slot = self.slot_manager.find_available_slot(
                state.selected_doctor, state.preferred_day, state.preferred_time
            )
            if slot:
                state.selected_slot = slot
                state.step = "confirm"
                doctor_name = state.selected_doctor["name"] if state.selected_doctor else "ڈاکٹر"
                return (
                    f"{doctor_name} کے ساتھ {slot['day']} کو {slot['time']} بجے "
                    f"اپوائنٹمنٹ دستیاب ہے۔ کیا آپ یہ بک کرنا چاہتے ہیں؟"
                )
            return NO_SLOTS_AVAILABLE.format(
                doctor=state.selected_doctor["name"] if state.selected_doctor else "ڈاکٹر"
            )

        if state.step == "confirm":
            if intent == Intent.CONFIRM or "ہاں" in text or "جی" in text:
                return await self._book_appointment(state, session_id)
            elif intent == Intent.DENY:
                state.step = "ask_time"
                return ASK_PREFERRED_TIME
            return "براہ کرم ہاں یا نہیں میں جواب دیں۔"

        response = await self.llm.generate_response(text, state)
        return response

    async def _book_appointment(self, state: ConversationState, session_id: str) -> str:
        ref_no = str(uuid.uuid4())[:8].upper()
        appointment = {
            "ref_no": ref_no,
            "patient_name": state.patient_name,
            "patient_phone": state.patient_phone,
            "symptoms": state.symptoms,
            "doctor_id": state.selected_doctor["id"] if state.selected_doctor else None,
            "doctor_name": state.selected_doctor["name"] if state.selected_doctor else None,
            "day": state.selected_slot["day"] if state.selected_slot else None,
            "time": state.selected_slot["time"] if state.selected_slot else None,
            "session_id": session_id,
        }
        await self.db.save_appointment(appointment)
        self.slot_manager.mark_slot_booked(
            state.selected_doctor, state.selected_slot
        )
        del self.sessions[session_id]
        return APPOINTMENT_CONFIRM.format(
            doctor=appointment["doctor_name"],
            date=appointment["day"],
            time=appointment["time"],
            ref_no=ref_no,
        )

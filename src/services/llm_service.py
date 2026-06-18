import os
import google.generativeai as genai
from agent.urdu_prompts import SYSTEM_PROMPT, ERROR_RESPONSE


class GeminiService:
    def __init__(self):
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        self.model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            system_instruction=SYSTEM_PROMPT,
        )
        self.chat_sessions: dict = {}

    def _get_chat(self, session_id: str):
        if session_id not in self.chat_sessions:
            self.chat_sessions[session_id] = self.model.start_chat(history=[])
        return self.chat_sessions[session_id]

    async def generate_response(self, user_message: str, state=None, session_id: str = "default") -> str:
        import asyncio

        context = ""
        if state:
            if state.patient_name:
                context += f"مریض کا نام: {state.patient_name}\n"
            if state.symptoms:
                context += f"علامات: {state.symptoms}\n"
            if state.selected_doctor:
                context += f"منتخب ڈاکٹر: {state.selected_doctor['name']}\n"

        prompt = f"{context}\nمریض کہہ رہا ہے: {user_message}" if context else user_message

        try:
            loop = asyncio.get_event_loop()
            chat = self._get_chat(session_id)
            response = await loop.run_in_executor(
                None, lambda: chat.send_message(prompt)
            )
            return response.text
        except Exception:
            return ERROR_RESPONSE

    def clear_session(self, session_id: str):
        self.chat_sessions.pop(session_id, None)

# src/main.py

from fastapi import FastAPI, WebSocket
from agent.conversation import UrduHealthcareAgent
from services.stt_service import UrduSTTService
from services.tts_service import UrduTTSService
from transports.whatsapp_call import router as wa_router
import uuid

app = FastAPI(title="Urdu Healthcare Agent")
app.include_router(wa_router)

agent = UrduHealthcareAgent()
stt = UrduSTTService()
tts = UrduTTSService()

@app.websocket("/ws/call/{session_id}")
async def websocket_call(
    websocket: WebSocket, 
    session_id: str
):
    await websocket.accept()
    
    # Send greeting
    greeting = "السلام علیکم! میں آپ کی طبی معاون ہوں۔ آپ کی کیا مدد کر سکتی ہوں؟"
    audio = await tts.synthesize(greeting)
    await websocket.send_bytes(audio)
    
    while True:
        # Receive audio from patient
        audio_data = await websocket.receive_bytes()
        
        # Convert speech to text
        text = await stt.transcribe(audio_data)
        
        # Process with agent
        response_text = await agent.process_message(
            text, 
            session_id
        )
        
        # Convert response to speech
        response_audio = await tts.synthesize(
            response_text
        )
        
        # Send back to patient
        await websocket.send_bytes(response_audio)

@app.post("/api/text-chat")
async def text_chat(
    message: str,
    session_id: str = None
):
    """For testing without voice"""
    if not session_id:
        session_id = str(uuid.uuid4())
    
    response = await agent.process_message(
        message, 
        session_id
    )
    
    return {
        "session_id": session_id,
        "response": response
    }

@app.get("/api/appointments")
async def get_appointments():
    from database.mongodb import MongoDB
    db = MongoDB()
    appointments = list(
        db.db.appointments.find({}, {"_id": 0})
    )
    return appointments
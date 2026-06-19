import os
import asyncio
import audioop
import logging
import struct
from typing import Optional

import aiohttp
from aiortc import RTCPeerConnection, RTCSessionDescription, AudioStreamTrack
from aiortc.mediastreams import AudioFrame
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import PlainTextResponse

from agent.conversation import UrduHealthcareAgent
from schema.whatsapp import WhatsAppWebhookPayload, CallEvent
from services.stt_service import UrduSTTService
from services.tts_service import UrduTTSService

logger = logging.getLogger(__name__)

router = APIRouter()

_agent = UrduHealthcareAgent()
_stt = UrduSTTService()
_tts = UrduTTSService()

WA_ACCESS_TOKEN = os.environ.get("WA_ACCESS_TOKEN", "")
WA_PHONE_NUMBER_ID = os.environ.get("WA_PHONE_NUMBER_ID", "")
WA_WEBHOOK_VERIFY_TOKEN = os.environ.get("WA_WEBHOOK_VERIFY_TOKEN", "")
META_GRAPH_URL = "https://graph.facebook.com/v25.0"

# Active RTCPeerConnections, keyed by call_id
_sessions: dict[str, RTCPeerConnection] = {}

# Silence detection constants
_SAMPLE_RATE_WA = 48000       # WebRTC / aiortc default
_SAMPLE_RATE_GOOGLE = 16000   # Google STT/TTS
_SILENCE_THRESHOLD = 300      # RMS threshold below which audio is silence
_SILENCE_WINDOW_MS = 400      # ms of silence to trigger STT
_MAX_BUFFER_MS = 4000         # ms of audio max before forcing STT


# ---------------------------------------------------------------------------
# Webhook verification (GET)
# ---------------------------------------------------------------------------

@router.get("/webhooks/whatsapp")
async def verify_webhook(request: Request):
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == WA_WEBHOOK_VERIFY_TOKEN:
        logger.info("WhatsApp webhook verified")
        return PlainTextResponse(content=challenge)

    raise HTTPException(status_code=403, detail="Verification failed")


# ---------------------------------------------------------------------------
# Webhook event receiver (POST)
# ---------------------------------------------------------------------------

@router.post("/webhooks/whatsapp")
async def receive_webhook(payload: WhatsAppWebhookPayload, background: BackgroundTasks):
    for event in payload.get_call_events():
        if event.event == "connect":
            background.add_task(_handle_connect, event)
        elif event.event == "terminate":
            background.add_task(_handle_terminate, event.id)
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Call connect handler
# ---------------------------------------------------------------------------

async def _handle_connect(event: CallEvent):
    call_id = event.id
    logger.info("Incoming WA call %s from %s", call_id, event.from_)

    if not event.session or not event.session.sdp:
        logger.error("No SDP in connect event for call %s", call_id)
        return

    pc = RTCPeerConnection()
    _sessions[call_id] = pc

    # Outgoing audio track (agent responses)
    agent_track = AgentAudioTrack()
    pc.addTrack(agent_track)

    # Incoming audio track handler
    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            asyncio.ensure_future(_audio_receive_loop(track, agent_track, call_id))

    @pc.on("connectionstatechange")
    async def on_state_change():
        logger.info("WA call %s connection state: %s", call_id, pc.connectionState)
        if pc.connectionState in ("failed", "closed"):
            await _cleanup(call_id)

    try:
        # Set remote SDP offer from WhatsApp
        await pc.setRemoteDescription(
            RTCSessionDescription(sdp=event.session.sdp, type=event.session.sdp_type)
        )

        # Generate SDP answer
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        # Wait for ICE gathering to complete (max 10s)
        if pc.iceGatheringState != "complete":
            done = asyncio.Event()

            @pc.on("icegatheringstatechange")
            def on_ice():
                if pc.iceGatheringState == "complete":
                    done.set()

            await asyncio.wait_for(done.wait(), timeout=10.0)

        sdp_answer = pc.localDescription.sdp

        # Send pre_accept with our SDP answer
        await _graph_call_action(call_id, "pre_accept", sdp_answer)

        # Send accept
        await _graph_call_action(call_id, "accept")

        logger.info("WA call %s accepted", call_id)

    except asyncio.TimeoutError:
        logger.error("ICE gathering timed out for call %s", call_id)
        await _graph_call_action(call_id, "reject")
        await _cleanup(call_id)
    except Exception as exc:
        logger.exception("Error handling connect for call %s: %s", call_id, exc)
        await _graph_call_action(call_id, "reject")
        await _cleanup(call_id)


# ---------------------------------------------------------------------------
# Call terminate handler
# ---------------------------------------------------------------------------

async def _handle_terminate(call_id: str):
    logger.info("WA call %s terminated", call_id)
    await _cleanup(call_id)


async def _cleanup(call_id: str):
    pc = _sessions.pop(call_id, None)
    if pc:
        await pc.close()


# ---------------------------------------------------------------------------
# Audio receive loop: WhatsApp → STT → Agent → TTS → WhatsApp
# ---------------------------------------------------------------------------

async def _audio_receive_loop(track, agent_track: "AgentAudioTrack", call_id: str):
    pcm_buffer = bytearray()
    silence_samples = 0
    samples_per_ms_16k = _SAMPLE_RATE_GOOGLE // 1000

    while True:
        try:
            frame: AudioFrame = await asyncio.wait_for(track.recv(), timeout=30.0)
        except asyncio.TimeoutError:
            logger.info("WA call %s audio track timed out", call_id)
            break
        except Exception:
            break

        # aiortc decodes Opus to PCM s16 at 48kHz; resample to 16kHz for Google STT
        raw_48k = bytes(frame.planes[0])
        channels = len(frame.layout.channels)
        if channels > 1:
            raw_48k = audioop.tomono(raw_48k, 2, 0.5, 0.5)

        pcm_16k, _ = audioop.ratecv(raw_48k, 2, 1, _SAMPLE_RATE_WA, _SAMPLE_RATE_GOOGLE, None)
        pcm_buffer.extend(pcm_16k)

        # Track silence
        rms = audioop.rms(pcm_16k, 2)
        frame_ms = (len(pcm_16k) // 2) // samples_per_ms_16k
        if rms < _SILENCE_THRESHOLD:
            silence_samples += frame_ms
        else:
            silence_samples = 0

        buffer_ms = (len(pcm_buffer) // 2) // samples_per_ms_16k

        should_process = (
            silence_samples >= _SILENCE_WINDOW_MS and buffer_ms > 100
        ) or buffer_ms >= _MAX_BUFFER_MS

        if should_process:
            chunk = bytes(pcm_buffer)
            pcm_buffer.clear()
            silence_samples = 0
            asyncio.ensure_future(_process_utterance(chunk, agent_track, call_id))


async def _process_utterance(pcm_16k: bytes, agent_track: "AgentAudioTrack", call_id: str):
    try:
        text = await _stt.transcribe(pcm_16k)
        if not text or not text.strip():
            return

        logger.info("WA call %s STT: %s", call_id, text)
        response_text = await _agent.process_message(text, call_id)
        logger.info("WA call %s agent: %s", call_id, response_text)

        tts_pcm = await _tts.synthesize(response_text)
        agent_track.push_audio(tts_pcm)
    except Exception:
        logger.exception("Error processing utterance for call %s", call_id)


# ---------------------------------------------------------------------------
# Meta Graph API client
# ---------------------------------------------------------------------------

async def _graph_call_action(call_id: str, action: str, sdp_answer: Optional[str] = None):
    body = {
        "messaging_product": "whatsapp",
        "call_id": call_id,
        "action": action,
    }
    if sdp_answer:
        body["session"] = {"sdp_type": "answer", "sdp": sdp_answer}

    url = f"{META_GRAPH_URL}/{WA_PHONE_NUMBER_ID}/calls"
    headers = {
        "Authorization": f"Bearer {WA_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=body, headers=headers) as resp:
            data = await resp.json()
            if resp.status != 200:
                logger.error("Meta API %s failed (%s): %s", action, resp.status, data)
            else:
                logger.info("Meta API %s success for call %s", action, call_id)
            return data


# ---------------------------------------------------------------------------
# AgentAudioTrack — sends TTS audio back over WebRTC
# ---------------------------------------------------------------------------

class AgentAudioTrack(AudioStreamTrack):
    kind = "audio"

    def __init__(self):
        super().__init__()
        self._queue: asyncio.Queue = asyncio.Queue()
        self._timestamp = 0
        # 20ms frames at 48kHz, mono, s16 = 960 samples per frame
        self._samples_per_frame = 960
        self._sample_rate = _SAMPLE_RATE_WA

    def push_audio(self, pcm_16k: bytes):
        # Resample 16kHz → 48kHz
        pcm_48k, _ = audioop.ratecv(pcm_16k, 2, 1, _SAMPLE_RATE_GOOGLE, _SAMPLE_RATE_WA, None)
        self._queue.put_nowait(pcm_48k)

    async def recv(self) -> AudioFrame:
        import fractions
        import av

        bytes_per_frame = self._samples_per_frame * 2  # s16 = 2 bytes per sample

        # Try to get audio from queue; fall back to silence
        try:
            chunk = await asyncio.wait_for(self._queue.get(), timeout=0.02)
        except asyncio.TimeoutError:
            chunk = b"\x00" * bytes_per_frame

        # Pad or truncate to exactly one frame
        if len(chunk) < bytes_per_frame:
            chunk = chunk + b"\x00" * (bytes_per_frame - len(chunk))
        elif len(chunk) > bytes_per_frame:
            # Re-queue the remainder
            self._queue.put_nowait(chunk[bytes_per_frame:])
            chunk = chunk[:bytes_per_frame]

        # Build AudioFrame
        frame = AudioFrame(format="s16", layout="mono", samples=self._samples_per_frame)
        frame.planes[0].update(chunk)
        frame.sample_rate = self._sample_rate
        frame.pts = self._timestamp
        frame.time_base = fractions.Fraction(1, self._sample_rate)
        self._timestamp += self._samples_per_frame

        return frame

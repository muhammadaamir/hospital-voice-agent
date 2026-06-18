import os
from google.cloud import texttospeech


class UrduTTSService:
    def __init__(self):
        self.client = texttospeech.TextToSpeechClient()
        self.voice = texttospeech.VoiceSelectionParams(
            language_code="ur-PK",
            ssml_gender=texttospeech.SsmlVoiceGender.FEMALE,
        )
        self.audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
            speaking_rate=0.9,
            pitch=0.0,
        )

    async def synthesize(self, text: str) -> bytes:
        import asyncio
        synthesis_input = texttospeech.SynthesisInput(text=text)

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.synthesize_speech(
                input=synthesis_input,
                voice=self.voice,
                audio_config=self.audio_config,
            ),
        )
        return response.audio_content

    async def synthesize_ssml(self, ssml: str) -> bytes:
        import asyncio
        synthesis_input = texttospeech.SynthesisInput(ssml=ssml)

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.synthesize_speech(
                input=synthesis_input,
                voice=self.voice,
                audio_config=self.audio_config,
            ),
        )
        return response.audio_content

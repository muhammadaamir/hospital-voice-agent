import os
import io
import asyncio
from google.cloud import speech


class UrduSTTService:
    def __init__(self):
        self.client = speech.SpeechAsyncClient()
        self.config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
            language_code="ur-PK",
            alternative_language_codes=["en-US"],
            enable_automatic_punctuation=True,
        )

    async def transcribe(self, audio_bytes: bytes) -> str:
        audio = speech.RecognitionAudio(content=audio_bytes)
        response = await self.client.recognize(config=self.config, audio=audio)

        transcript = ""
        for result in response.results:
            transcript += result.alternatives[0].transcript + " "

        return transcript.strip()

    async def transcribe_streaming(self, audio_generator):
        requests = (
            speech.StreamingRecognizeRequest(audio_content=chunk)
            for chunk in audio_generator
        )
        streaming_config = speech.StreamingRecognitionConfig(
            config=self.config,
            interim_results=False,
        )
        responses = await self.client.streaming_recognize(streaming_config, requests)

        async for response in responses:
            for result in response.results:
                if result.is_final:
                    yield result.alternatives[0].transcript

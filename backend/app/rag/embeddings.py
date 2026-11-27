"""LangChain embedding adapter with shared budgets and explicitly disabled SDK retries."""

import math
import time

from google import genai
from google.genai.types import HttpOptions, HttpRetryOptions
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.ai.llm_client import ensure_available, perform
from app.core.config import get_settings


class BoundedGeminiEmbeddings(Embeddings):
    def __init__(self, scan_id: str, deadline: float):
        self.scan_id, self.deadline = scan_id, deadline

    def _embed(self, texts: list[str], query: bool):
        ensure_available()
        settings = get_settings()

        def invoke(timeout):
            adapter = GoogleGenerativeAIEmbeddings(model=settings.gemini_embedding_model,
                      api_key=settings.gemini_api_key.get_secret_value(), vertexai=False,
                      output_dimensionality=768)
            # The pinned embedding integration ignores request_options for HttpOptions. Inject its
            # documented public client field so timeout and attempt bounds apply to the actual call.
            adapter.client.close()
            adapter.client = genai.Client(api_key=settings.gemini_api_key.get_secret_value(), vertexai=False,
                http_options=HttpOptions(timeout=int(timeout * 1000), retry_options=HttpRetryOptions(attempts=1)))
            try:
                if query:
                    return [adapter.embed_query(texts[0])]
                return adapter.embed_documents(texts, batch_size=settings.embedding_batch_size)
            finally:
                adapter.client.close()

        return perform("embedding", self.scan_id, max(1, math.ceil(sum(map(len, texts)) / 3)), invoke, self.deadline)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        settings = get_settings()
        result = []
        batch = []
        characters = 0
        for text in texts:
            # Stay below the integration's 20k-token internal split even for punctuation-heavy code,
            # so every provider request is represented by one shared rate-limit reservation.
            if batch and (len(batch) >= settings.embedding_batch_size or characters + len(text) > 8000):
                result.extend(self._embed(batch, False))
                batch, characters = [], 0
            batch.append(text)
            characters += len(text)
        if batch:
            result.extend(self._embed(batch, False))
        return result

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], True)[0]

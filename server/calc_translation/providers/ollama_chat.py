"""Configured Ollama chat client used by post-meeting summarization."""

import ollama

from calc_translation.config import settings


class OllamaChat:
    def __init__(self):
        client_kwargs = {"host": settings.OLLAMA_BASE_URL}
        token = (settings.OLLAMA_API_KEY or "").strip()
        if token:
            client_kwargs["headers"] = {"Authorization": f"Bearer {token}"}
        self.client = ollama.AsyncClient(**client_kwargs)
        self.model = settings.OLLAMA_MODEL

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        response = await self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response["message"]["content"]

from openai import AsyncOpenAI
from typing import Any

from app.llm.base import BaseLLM
from app.config.settings import OpenAISettings
from .prompt import *

class OpenAILLM(BaseLLM):
    def __init__(self, config:OpenAISettings):
        self.config = config
        self.client = AsyncOpenAI(api_key=config.api_key)
        self.model_name = config.model_name

    async def generate(self, system_prompt: str, user_prompt: str, **options) -> str:
        query = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
        }
        query.update(options)
        response = await self.client.chat.completions.create(**query)

        return response.choices[0].message.content
from typing import Any, Dict

from app.config.settings import LLMSettings
from .base import BaseLLM

class LLMFactory:
    _instances: Dict[str, BaseLLM] = {}

    @classmethod
    def create_llm(cls, config: LLMSettings):
        if config.provider == "openai":
            instance_key = f"openai_{config.model_name}"
            if instance_key not in cls._instances:
                from app.llm.openai_llm import OpenAILLM
                cls._instances[instance_key] = OpenAILLM(config)
        else:
            raise NotImplementedError(f"provider: {config.provider} is not served")
        
        return cls._instances[instance_key]
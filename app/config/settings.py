import os
from typing import Literal, Union, Annotated, Dict
from pydantic import BaseModel, Field
import yaml

class OpenAISettings(BaseModel):
    provider: Literal["openai"]
    api_key: str
    model_name: str
    temperature: float

LLMSettings = Annotated[Union[OpenAISettings], Field(discriminator="provider")]

class RedisSettings(BaseModel):
    host: str = 'localhost'
    port: int = 6379
    db: int = 0
    password: str = None
    window_size: int = 5

class ServerSettings(BaseModel):
    host: str
    port: int
    reload: bool
    redis: RedisSettings = RedisSettings()

class PlannerSettings(BaseModel):
    llm: LLMSettings

class FilterSettings(BaseModel):
    prompt_threshold: int
    llm: LLMSettings

class PreprocessSettings(BaseModel):
    llm: LLMSettings

class PostProcessSettings(BaseModel):
    llm: LLMSettings

class ToolBaseSettings(BaseModel):
    enabled: bool = False
    description: str = ""
    spec: Dict[str, str] = {}

class ToolReasonSettings(ToolBaseSettings):
    llm: LLMSettings

class HttpxSettings(BaseModel):
    timeout: float
    max_connections: int
    max_keepalive_connections: int

class SerpAPISettings(BaseModel):
    endpoint: str
    api_key: str
    exclude: list

class JinaSettings(BaseModel):
    url_prefix: str

class ToolWebCrawlingSettings(ToolBaseSettings):
    httpx: HttpxSettings
    serpapi: SerpAPISettings
    jina: JinaSettings

class CategoryBaseSeetings(BaseModel):
    path: str
    description: str

class CategoryReasonSettings(CategoryBaseSeetings):
    reason: ToolReasonSettings

class CategoryWebSearchSettings(CategoryBaseSeetings):
    web_crawler: ToolWebCrawlingSettings

class ToolsSettings(BaseModel):
    reason: CategoryReasonSettings
    web_search: CategoryWebSearchSettings

class ExecutorSettings(BaseModel):
    system_max_limit: int
    user_max_limit: int
    filter: FilterSettings
    preprocess: PreprocessSettings
    postprocess: PostProcessSettings
    tools: ToolsSettings

class AnswerGeneratorSettings(BaseModel):
    llm: LLMSettings

class OrchestratorSettings(BaseModel):
    max_replan_count: int
    planner: PlannerSettings
    executor: ExecutorSettings
    answer_generator: AnswerGeneratorSettings
    


class Settings(BaseModel):
    server: ServerSettings
    orchestrator: OrchestratorSettings

    @classmethod
    def parse(cls) -> "Settings":
        config_path = os.getenv("CONFIG_PATH")
        if not config_path:
            raise RuntimeError("config path environment variable CONFIG_PATH is not set")

        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return cls(**data)
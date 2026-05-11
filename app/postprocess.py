import json
from app.config.settings import PostProcessSettings
from app.types import ToolSpec, PostProcessResult
from app.llm.factory import LLMFactory
from app.llm.prompt import EXECUTOR_POSTPROCESS_SYSTEM_PROMPT, EXECUTOR_POSTPROCESS_USER_PROMPT

class PostProcess:
    def __init__(self, config: PostProcessSettings):
        self.config = config
        self.llm = LLMFactory.create_llm(self.config.llm)


    # todo: 지금은 web search 전용 postprocess. 이후 툴이 추가되면 로직 추가 필요
    async def postprocess(self, tool_spec: ToolSpec, tool_params: dict, node_instruction: str, node_result: str, next_instructions: list[str]) -> PostProcessResult:
        user_prompt = EXECUTOR_POSTPROCESS_USER_PROMPT.format(
            tool_name=tool_spec.name,
            tool_spec_description=tool_spec.description,
            node_instruction=node_instruction,
            tool_params=json.dumps(tool_params, indent=2),
            node_result=node_result,
            next_instructions_list="\n".join([f"- {instruction}" for instruction in next_instructions])
        )

        result = await self.llm.generate(
            system_prompt=EXECUTOR_POSTPROCESS_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=self.config.llm.temperature,
            max_tokens=2048,
            response_format={"type": "json_object"}
        )

        try:
            print(f"result postprocess: {result}")
            result_obj = PostProcessResult.model_validate_json(result)
            return result_obj
        except Exception as ex:
            raise RuntimeError(f"invalid type of postprocess result: {ex}")
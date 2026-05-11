from app.config.settings import ToolReasonSettings
from app.tools.base import BaseTool
from app.llm.base import BaseLLM
from app.llm.factory import LLMFactory
from app.llm.prompt import REASONING_ROOT_SYSTEM_PROMPT, REASONING_ROOT_USER_PROMPT, REASONING_SYSTEM_PROMPT, REASONING_USER_PROMPT
from app.types import ReasonRequest

class Reason(BaseTool):
    def __init__(self, config: ToolReasonSettings):
        self.config = config
        self.llm: BaseLLM = LLMFactory.create_llm(self.config.llm)

    async def run(self, query: ReasonRequest) -> str:
        if query.upstream_nodes:
            print("[tool_reason] (with upstream) in")
            system_prompt = REASONING_SYSTEM_PROMPT

            upstream_context_list = [
                f"---\n**ID**: {node.metadata.turn_id}{node.metadata.node_id}\n"
                f"**INSTRUCTION**: {node.metadata.instruction}\n"
                f"**CONTENT**: {node.results}\n"
                for node in query.upstream_nodes
            ]
            
            user_prompt = REASONING_USER_PROMPT.format(
                origin_query=query.origin_query,
                instruction=query.instruction,
                upstream_nodes_data="\n".join(upstream_context_list),
            )
        else:
            print("[tool_reason] (without upstream) in")
            system_prompt = REASONING_ROOT_SYSTEM_PROMPT

            user_prompt = REASONING_ROOT_USER_PROMPT.format(
                origin_query=query.origin_query,
                instruction=query.instruction,
            )

        return await self.llm.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=self.config.llm.temperature,
        )

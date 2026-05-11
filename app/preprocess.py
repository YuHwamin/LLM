import json
from typing import List

from app.config.settings import PreprocessSettings
from app.llm.factory import LLMFactory
from app.llm.prompt import *
from app.types import PlanNode, NodeInfo, ToolSpec, PreprocessResult

class Preprocess:
    def __init__(self, config: PreprocessSettings):
        self.config = config
        self.llm = LLMFactory.create_llm(self.config.llm)

    async def preprocess(
            self,
            origin_query: str,
            current_node: PlanNode,
            upstream_nodes: List[NodeInfo],
            tool_specs: dict[str, ToolSpec]
        ) -> PreprocessResult:
        upstream_context_list = [
            f"---\n**ID**: {node.metadata.turn_id}{node.metadata.node_id}\n"
            f"**INSTRUCTION**: {node.metadata.instruction}\n"
            f"**CONTENT**: {str(node.results)}\n"
            for node in upstream_nodes
        ]

        tools_menu_json = json.dumps(
            {k: v.model_dump() for k, v in tool_specs.items()}, 
            indent=2, 
            ensure_ascii=False
        )

        user_prompt = EXECUTOR_PREPROCESS_USER_PROMPT.format(
            origin_query=origin_query,
            node_instruction=current_node.instruction,
            upstream_data_formatted="\n".join(upstream_context_list),
            category=current_node.task,
            tools_menu_json=tools_menu_json
        )

        result = await self.llm.generate(
            system_prompt=EXECUTOR_PREPROCESS_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=self.config.llm.temperature,
            response_format={"type": "json_object"},
        )

        try:
            print(f"result preprocess: {result}")
            result_obj = PreprocessResult.model_validate_json(result)
            return result_obj
        except Exception as ex:
            raise RuntimeError(f"invalid type of preprocess result: {ex}")
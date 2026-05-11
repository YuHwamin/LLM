from app.config.settings import PlannerSettings, ToolsSettings
from app.llm.base import BaseLLM
from app.llm.factory import LLMFactory
from app.llm.prompt import PLANNER_SYSTEM_PROMPT, PLANNER_USER_PROMPT
from app.turn_context import TurnContext
from app.types import ExecutionPlan

class Planner:
    def __init__(self, config: PlannerSettings, tools_config: ToolsSettings):
        self.config = config
        self.llm: BaseLLM = LLMFactory.create_llm(self.config.llm)

        task_list = []
        category_description_list = []
        for category, category_setting in tools_config:
            is_enabled = any(tool.enabled for name, tool in category_setting if name not in ["path", "description"])
            if is_enabled:
                task_list.append(category)
                category_description_list.append(f"- {category}: {category_setting.description}")

        self.task_list_description = " | ".join(task_list)
        self.category_description = "\n".join(category_description_list)

        self.system_prompt = PLANNER_SYSTEM_PROMPT.format(
            category_descriptions=self.category_description,
            task_list=self.task_list_description,
        )

    async def plan(self, ctx: TurnContext) -> ExecutionPlan:
        if not ctx.meta_history:
            history_context = "No previous history available. This is the start of a new session."
        else:
            chat_lines = ["[Section 1: Chat History]"]
            node_lines = ["\n---\n\n[Section 2: Executed Nodes Data]"]

            for h in ctx.meta_history:
                chat_lines.append(f"Turn {h.turn_id} | User: {h.chat.user} | Assistant: {h.chat.assistant}")
                
                for node_id, meta in h.node_metadata.items():
                    node_lines.append(
                        f"- ID: {meta.node_id} (Turn {h.turn_id}) | Tool: {meta.tool_name} | Task: {meta.instruction}"
                    )

            history_context = "\n".join(chat_lines + node_lines)

        user_prompt = PLANNER_USER_PROMPT.format(
            current_turn_id=ctx.turn_id,
            history_context=history_context,
            query=ctx.origin_query,
        )

        plan = await self.llm.generate(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            temperature=self.config.llm.temperature,
            response_format={"type": "json_object"}
        )

        try:
            print(f"result plan: {plan}")
            return ExecutionPlan.model_validate_json(plan)
        except Exception as ex:
            raise RuntimeError(f"invalid type of plan: {ex}")
        
    # async def replan(self, ctx: TurnContext) -> ExecutionPlan:
        
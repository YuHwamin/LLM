from app.config.settings import AnswerGeneratorSettings
from app.llm.base import BaseLLM
from app.llm.factory import LLMFactory
from app.llm.prompt import ANSWER_GENERATOR_SYSTEM_PROMPT, ANSWER_GENERATOR_USER_PROMPT
from app.turn_context import TurnContext

class AnswerGenerator:
    def __init__(self, config: AnswerGeneratorSettings):
        self.config = config
        self.llm: BaseLLM = LLMFactory.create_llm(self.config.llm)

    async def generate(self, ctx: TurnContext):
        leaf_node_results = ctx.get_leaf_node_results()

        for meta_history in ctx.meta_history:
            meta_history.turn_id
            meta_history.chat.assistant
            meta_history.chat.user

        user_prompt = ANSWER_GENERATOR_USER_PROMPT.format(
            query=ctx.origin_query,
            chat_history="\n".join([f"[Turn {meta_history.turn_id}]\nUser: {meta_history.chat.user}\nAssistant: {meta_history.chat.assistant}" for meta_history in ctx.meta_history]),
            entire_plan=ctx.current_plan.model_dump_json(indent=2, exclude="thought"),
            leaf_node_results="\n".join([f"[{node_id} Result]: \n{results}" for node_id, results in leaf_node_results.items()])
        )

        print(user_prompt)

        response = await self.llm.generate(
            system_prompt=ANSWER_GENERATOR_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=self.config.llm.temperature,
        )
        
        return response.strip()
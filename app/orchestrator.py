from app.types import Request, ChatHistory
from app.config.settings import OrchestratorSettings
from app.turn_context import TurnContext
from app.redis import RedisManager
from app.planner import Planner
from app.executor import Executor
from app.answer_generator import AnswerGenerator
from app.exception import ReplanRequiredException

class Orchestrator:
    def __init__(self, config: OrchestratorSettings, redis_manager: RedisManager):
        self.config = config
        self.redis_manager = redis_manager

        self.planner = Planner(config=config.planner, tools_config=config.executor.tools)
        self.executor = Executor(config=config.executor)
        self.answer_generator = AnswerGenerator(config.answer_generator)

    async def run(self, request: Request) -> str:
        session_id = await self.redis_manager.create_new_session() if not request.session_id else request.session_id
        turn_id = await self.redis_manager.get_next_turn_id(session_id)

        ctx = TurnContext(session_id=session_id, turn_id=turn_id, origin_query=request.query)
        meta_history = await self.redis_manager.get_meta_history(session_id)
        ctx.set_meta_history(meta_history)

        plan = await self.planner.plan(ctx)
        print(plan)
        ctx.set_current_plan(plan)
        results_history = await self.redis_manager.get_results_history(session_id, ctx.past_deps)
        ctx.set_results_history(results_history)

        while ctx.replan_count < self.config.max_replan_count:
            try:
                node_results = await self.executor.execute(ctx)
                print(node_results)
                ctx.set_node_results(node_results)
                final_answer = await self.answer_generator.generate(ctx)
                await self.redis_manager.set_history(
                    session_id=session_id,
                    turn_id=turn_id,
                    chat_history=ChatHistory(user=request.query, assistant=final_answer),
                    node_results=node_results,
                    ref_map=ctx.get_reference_map(),
                )
                await self.redis_manager.remove_old_history(session_id)
                return final_answer
            except ReplanRequiredException as ex:
                if not ex.turn_id and not ex.node_id:
                    ctx.current_plan = await self.planner.plan(ctx)
                    continue
                ctx.replan_count += 1
                if ctx.replan_count >= self.config.max_replan_count:
                    raise RuntimeError("todo")
                    # error or warning 로그
                    # origin query를 reason 툴에 바로 넣은 결과 생성
                ctx.set_partial_results(ex.partial_results)
                plan = self.planner.replan(ctx)
                continue
            except Exception as ex:
                raise ex
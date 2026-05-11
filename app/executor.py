import asyncio
from graphlib import TopologicalSorter
from typing import List

from app.config.settings import ExecutorSettings
from app.tools.factory import create_tools
from app.preprocess import Preprocess
from app.postprocess import PostProcess
from app.turn_context import TurnContext
from app.exception import ReplanRequiredException
import app.types as T

class DummySemaphore:
    async def __aenter__(self):
        return None
    async def __aexit__(self, exc_type, exc, tb):
        return None

class Executor:
    def __init__(self, config: ExecutorSettings):
        self.config: ExecutorSettings = config
        self.preprocess = Preprocess(self.config.preprocess)
        self.postprocess = PostProcess(self.config.postprocess)
        self.tools, self.tools_index = create_tools(config.tools)
        self.system_limit = self._set_semaphore(config.system_max_limit)

    def _set_semaphore(self, value: int):
        if value <= 0:
            return DummySemaphore()
        return asyncio.Semaphore(value)

    async def _execute_general(self, preprocess_result: T.PreprocessResult):
        print(f"[_execute_general] function: {self.tools[preprocess_result.tool.name].run}")
        print(f"[_execute_general] parameters: {preprocess_result.tool.parameters}")
        return await self.tools[preprocess_result.tool.name].run(**preprocess_result.tool.parameters)

    async def _execute_reason(self, origin_query: str, current_node: T.PlanNode, upstream_nodes: List[T.NodeInfo]) -> str:
        print("[_execute_reason] in")
        reason_context = T.ReasonRequest(
            origin_query=origin_query,
            instruction=current_node.instruction,
            upstream_nodes=upstream_nodes,
        )
        print(f"[_execute_reason] check: {self.tools["reason"]}")
        print(f"[_execute_reason] check: {reason_context}")
        return await self.tools["reason"].run(reason_context)

    async def execute(self, ctx: TurnContext):
        try:
            user_limit = self._set_semaphore(self.config.user_max_limit)
            ts = TopologicalSorter(ctx.graph)
            ts.prepare()
            active_tasks = set()

            node_results = ctx.get_initial_node_results()
            print(f"initial results: {node_results}")
            async def _run_node(node_id: str):
                try:
                    async with user_limit, self.system_limit:
                        if node_results[node_id]:
                            ts.done(node_id)
                            return
                        node = ctx.node_map[node_id]
                        print(f"[_run_node] in: {node_id}")
                        print(f"previous node results: {ctx.node_results}")

                        upstream_nodes = [node_results.get(dep) for dep in node.depends_on]
                        if node.task != "reason":
                            preprocess_result = await self.preprocess.preprocess(
                                origin_query=ctx.origin_query,
                                current_node=node,
                                upstream_nodes=upstream_nodes,
                                tool_specs=self.tools_index[node.task]
                            )

                            tool_result = await self._execute_general(preprocess_result)
                            postprocess_result = await self.postprocess.postprocess(
                                tool_spec=self.tools_index[node.task][preprocess_result.tool.name],
                                tool_params=preprocess_result.tool.parameters,
                                node_instruction=node.instruction,
                                node_result=tool_result,
                                next_instructions=ctx.successors[node_id],
                            )
                            if postprocess_result.replan:
                                raise ReplanRequiredException(
                                    turn_id=ctx.turn_id,
                                    node_id=node_id,
                                    hint=postprocess_result.hint,
                                    partial_results=node_results
                                )

                            node_result = T.NodeInfo(
                                metadata=T.NodeMetadata(
                                    turn_id=ctx.turn_id,
                                    node_id=node_id,
                                    instruction=node.instruction,
                                    tool_name=preprocess_result.tool.name,
                                ),
                                results=postprocess_result.refined_content,
                            )
                            node_results[node_id] = node_result
                        else:
                            tool_result = await self._execute_reason(
                                origin_query=ctx.origin_query,
                                current_node=node,
                                upstream_nodes=upstream_nodes,
                            )
                            print(tool_result)
                            node_result = T.NodeInfo(
                                metadata=T.NodeMetadata(
                                    node_id=node_id,
                                    turn_id=ctx.turn_id,
                                    instruction=node.instruction,
                                    tool_name="reason",
                                ),
                                results=tool_result,
                            )
                            node_results[node_id] = node_result
                        ts.done(node_id)
                except Exception:
                    raise 
                
            while ts.is_active():
                ready_nodes = ts.get_ready()
                for nid in ready_nodes:
                    task = asyncio.create_task(_run_node(nid))
                    active_tasks.add(task)
                
                if active_tasks:
                    done, pending = await asyncio.wait(
                        active_tasks, 
                        return_when=asyncio.FIRST_COMPLETED
                    )
                    for task in done:
                        if task.exception():
                            raise task.exception()
                    active_tasks = pending
                else:
                    if ts.is_active():
                        await asyncio.sleep(0.01)
            
            return node_results

        except Exception as ex:
            if active_tasks:
                for task in active_tasks:
                    if not task.done():
                        task.cancel()

                await asyncio.gather(*active_tasks, return_exceptions=True)
            raise ex
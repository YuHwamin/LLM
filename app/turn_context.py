from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Tuple
from app.exception import ReplanRequiredException
import app.types as T

class ExecutionAssets(BaseModel):
    graph: Dict[str, set]
    past_deps: List[T.NodeReference]
    node_map: Dict[str, T.PlanNode]
    leaf_node_ids: set

class TurnContext(BaseModel):
    session_id: str = Field(frozen=True)
    turn_id: int = Field(frozen=True)
    origin_query: str = Field(frozen=True)

    replan_count: int = 0
    meta_history: list[T.MetaHistory] = Field(default_factory=list)
    node_meta_map: dict[Tuple[int, str], T.NodeMetadata] = Field(default_factory=dict)
    node_results_history: Dict[Tuple[int, str], str] = Field(default_factory=dict)

    current_plan: Optional[T.ExecutionPlan] = None
    graph: Dict[str, set] = Field(default_factory=dict)
    successors: Dict[str, List[str]] = Field(default_factory=dict)
    past_deps: List[T.NodeReference] = Field(default_factory=list)
    node_map: Dict[str, T.PlanNode] = Field(default_factory=dict)
    leaf_node_ids: set = Field(default_factory=set)
    
    node_results: Dict[str, T.NodeInfo] = Field(default_factory=dict)
    partial_results: List[Dict[str, T.NodeInfo]] = Field(default_factory=list)

    def set_meta_history(self, meta_history: list[T.MetaHistory]):
        self.meta_history = meta_history
        self.node_meta_map = {
            (h.turn_id, node_id): meta
            for h in meta_history
            for node_id, meta in h.node_metadata.items()
        }

    def set_results_history(self, node_results_history: Dict[Tuple[int, str], T.NodeInfo]):
        if self.past_deps and not node_results_history:
            raise ReplanRequiredException(None, None, "", None)
        self.node_results_history = node_results_history

    def set_current_plan(self, plan: T.ExecutionPlan):
        self.current_plan = plan
        self.node_map = {node.id: node for node in self.current_plan.nodes}
        
        self.graph = {}
        self.successors = {node_id: [] for node_id in self.node_map}
        self.past_deps = []

        for node in self.current_plan.nodes:
            self.graph[node.id] = set(node.depends_on)

            if node.reference:
                ref = node.reference
                if (ref.turn_id, ref.node_id) not in self.node_meta_map:
                    raise ReplanRequiredException(None, None, "", None)
                self.past_deps.append(node.reference)
            
            for dep in node.depends_on:
                self.successors[dep].append(node.id)

        self.leaf_node_ids = {node_id for node_id, subs in self.successors.items() if not subs}

    def get_initial_node_results(self) -> dict[str, T.NodeInfo]:
        node_results = {}
        for node in self.current_plan.nodes:
            node_results[node.id] = None
            if node.reference:
                ref_key = (node.reference.turn_id, node.reference.node_id)
                if ref_key in self.node_results_history:
                    node_results[node.id] = T.NodeInfo(
                        metadata=T.NodeMetadata(
                            turn_id=self.turn_id,
                            node_id=node.id,
                            instruction=node.instruction,
                            tool_name=self.node_meta_map.get(ref_key).tool_name,
                        ),
                        results=self.node_results_history[ref_key],
                    )
                else:
                    raise RuntimeError("reference error")
        return node_results

    def set_node_results(self, node_results: dict[str, T.NodeInfo]):
        self.node_results = node_results

    def get_leaf_node_results(self):
        results = {}
        for node_id in self.leaf_node_ids:
            results[node_id] = self.node_results[node_id].results
        return results

    def get_reference_map(self):
        return {
            (self.turn_id, node.id): (node.reference.turn_id, node.reference.node_id)
            for node in self.current_plan.nodes if node.reference
        }

    def set_partial_results(self, partial_results: Dict[str, T.NodeInfo]):
        self.partial_results.append(partial_results)
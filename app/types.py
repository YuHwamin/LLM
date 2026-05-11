from pydantic import BaseModel, RootModel, Field
from typing import Any, List, Optional, Literal, Tuple

class Request(BaseModel):
    query: str
    session_id: Optional[str] = None

class Response(BaseModel):
    answer: str

class NodeReference(BaseModel):
    turn_id: int
    node_id: str

class PlanNode(BaseModel):
    id: str = Field(..., alias="node_id")
    task: Literal["web_search", "reason"]
    instruction: str
    reference: Optional[NodeReference]
    depends_on: List[str] = []
    condition: Optional[str] = None
    status: Literal["ready", "succeed", "failed"] = "ready"
    score: int = 0

class ChatHistory(BaseModel):
    user: str
    assistant: str

class NodeMetadata(BaseModel):
    node_id: str
    instruction: str
    tool_name: str = ""

class MetaHistory(BaseModel):
    turn_id: int
    chat: ChatHistory
    node_metadata: dict[str, NodeMetadata]

class ExecutionPlan(BaseModel):
    thought: str
    nodes: List[PlanNode]

class NodeInfo(BaseModel):
    metadata: NodeMetadata = None
    results: str = ""

class ToolSpec(BaseModel):
    name: str
    description: str
    spec: dict

class ToolOrder(BaseModel):
    name: str
    parameters: dict[str, Any]

class PreprocessResult(BaseModel):
    thought: str
    tool: ToolOrder

class PostProcessResult(BaseModel):
    replan: bool
    score: int = Field(ge=0, le=100)
    refined_content: str
    hint: Optional[str]

class ReasonRequest(BaseModel):
    origin_query: str
    instruction: str
    upstream_nodes: List[NodeInfo]

class ReasonResponse(BaseModel):
    thought: str
    content: str
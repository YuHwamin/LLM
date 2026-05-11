from fastapi import Request
from fastapi.responses import JSONResponse
import app.types as T

class ReplanRequiredException(Exception):
    def __init__(self, turn_id: int, node_id: str, hint: str, partial_results: dict[str, T.NodeInfo]):
        self.turn_id = turn_id
        self.node_id = node_id
        self.hint = hint
        self.partial_results = partial_results
        super().__init__(f"Replan required at {turn_id}-{node_id}: {hint}")

async def exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": str(exc)}
    )
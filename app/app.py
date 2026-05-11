from fastapi import FastAPI
from contextlib import asynccontextmanager

from app.orchestrator import Orchestrator
from app.types import Request, Response
from app.config.settings import Settings
from app.redis import RedisManager
from app.exception import exception_handler

@asynccontextmanager
async def lifespan(app: FastAPI):
    config = Settings.parse()
    redis_manager = RedisManager(config.server.redis)
    # for test
    await redis_manager.flush()
    app.state.orchestrator = Orchestrator(
        config=config.orchestrator,
        redis_manager=redis_manager,
    )
    yield
    

app = FastAPI(lifespan=lifespan)
app.add_exception_handler(Exception, exception_handler)

@app.post("/chat", response_model=Response)
async def chat(request: Request):
    result = await app.state.orchestrator.run(request)
    print(result)
    return Response(answer=result)
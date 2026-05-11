import json
import uuid
import redis.asyncio as redis
from typing import Dict, Tuple, List
from app.config.settings import RedisSettings
import app.types as T


class RedisManager:
    def __init__(self, config: RedisSettings):
        self.config = config
        self.r = redis.Redis(
            host=self.config.host,
            port=self.config.port,
            db=self.config.db,
            password=self.config.password,
            decode_responses=True,
        )

    async def flush(self):
        await self.r.flushdb()

    async def create_new_session(self):
        return str(uuid.uuid4())
    
    async def get_next_turn_id(self, session_id: str) -> int:
        counter_key = f"agent:{session_id}:turn_counter"
        return await self.r.incr(counter_key)

    async def get_meta_history(self, session_id: str) -> list[T.MetaHistory]:
        """
        통합 리스트를 조회하여 MetaHistory 객체 리스트를 반환합니다.
        """
        meta_key = f"agent:{session_id}:meta_key"
        raw_contexts = await self.r.lrange(meta_key, 0, -1)
        
        if not raw_contexts:
            return []

        history_list = []
        for raw_item in raw_contexts:
            try:
                history_list.append(T.MetaHistory.model_validate_json(raw_item))
            except Exception:
                continue
                    
        return history_list
       
    async def get_results_history(self, session_id: str, past_deps: List[T.NodeReference]) -> Dict[Tuple[int, str], str]:
        if not past_deps:
            return {}

        turns: Dict[int, List[str]] = {}
        for dep in past_deps:
            turns.setdefault(dep.turn_id, []).append(dep.node_id)

        session_key = f"agent:{session_id}"
        pipe = self.r.pipeline()
        for turn_id, node_ids in turns.items():
            pipe.hmget(f"{session_key}:{turn_id}:node_result", node_ids)

        raw_responses = await pipe.execute()
        node_results_history: Dict[Tuple[int, str], str] = {}
        for i, (turn_id, node_ids) in enumerate(turns.items()):
            results = raw_responses[i]
            
            for idx, node_id in enumerate(node_ids):
                val = results[idx]
                if val is None:
                    return {}
                node_results_history[(turn_id, node_id)] = val

        return node_results_history
    
    async def set_history(
        self, 
        session_id: str, 
        turn_id: int, 
        chat_history: T.ChatHistory,
        node_results: Dict[str, T.NodeInfo], 
        ref_map: Dict[Tuple[int, str], Tuple[int, str]]
    ):
        if not node_results:
            return

        meta_key = f"agent:{session_id}:meta_key"
        result_key = f"agent:{session_id}:{turn_id}:node_result"
        
        history_obj = T.MetaHistory(
            turn_id=turn_id,
            chat=chat_history,
            node_metadata={
                node_id: info.metadata 
                for node_id, info in node_results.items() 
            }
        )
        
        pipe = self.r.pipeline()

        pipe.rpush(meta_key, history_obj.model_dump_json())

        pipe.hset(result_key, mapping={
            node_id: (info.results if isinstance(info.results, str) else json.dumps(info.results))
            for node_id, info in node_results.items()
        })

        if ref_map:
            for (v_turn, v_id), (r_turn, r_id) in ref_map.items():
                pipe.hset(f"agent:{session_id}:{v_turn}:v2r", v_id, f"{r_turn}:{r_id}")
                pipe.sadd(f"agent:{session_id}:{r_turn}:r2v", f"{v_turn}:{v_id}")

        await pipe.execute()


    async def remove_old_history(self, session_id: str):
        meta_key = f"agent:{session_id}:meta_key"

        curr_len = await self.r.llen(meta_key)
        if curr_len <= self.config.window_size:
            return

        old_context_raw = await self.r.lindex(meta_key, 0)
        if not old_context_raw:
            return
        
        old_history = T.MetaHistory.model_validate_json(old_context_raw)
        old_turn_id = old_history.turn_id

        for node_id in old_history.node_metadata.keys():
            r2v_key = f"agent:{session_id}:{old_turn_id}:r2v"
            v_nodes = await self.r.smembers(r2v_key)
            
            if v_nodes:
                original_result = await self.r.hget(f"agent:{session_id}:{old_turn_id}:node_result", node_id)
                if original_result:
                    for v_node_info in v_nodes:
                        v_turn, v_node_id = v_node_info.decode().split(":")
                        await self.r.hset(f"agent:{session_id}:{v_turn}:node_result", v_node_id, original_result)
            
            await self.r.delete(r2v_key)

        pipe = self.r.pipeline()
        pipe.ltrim(meta_key, 1, -1)
        pipe.delete(f"agent:{session_id}:{old_turn_id}:node_result")
        pipe.delete(f"agent:{session_id}:{old_turn_id}:v2r")
        await pipe.execute()


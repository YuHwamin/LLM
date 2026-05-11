from abc import ABC, abstractmethod
from typing import Any

class BaseTool(ABC):
    @abstractmethod
    def run(self, query: Any) -> Any:
        pass


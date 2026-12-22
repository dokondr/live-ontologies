
from abc import ABC, abstractmethod
from dataclasses import dataclass

class LLM(ABC):

    @abstractmethod
    def ask_llm(self, query: str, text: str = "") -> str:
        pass







    
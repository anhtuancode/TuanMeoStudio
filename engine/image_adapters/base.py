from abc import ABC, abstractmethod


class BaseImageAdapter(ABC):
    name: str
    model: str

    @abstractmethod
    def generate(self, prompt: str, seed: int, negative_prompt: str | None = None) -> bytes:
        """Return encoded image bytes."""

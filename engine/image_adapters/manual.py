from .base import BaseImageAdapter


class ManualAdapter(BaseImageAdapter):
    name = "manual"
    model = "existing-image"

    def generate(self, prompt, seed, negative_prompt=None):
        raise ValueError("Manual provider requires an existing scene image")

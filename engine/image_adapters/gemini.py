import base64
from pathlib import Path
from phase2_common import env, post_json
from .base import BaseImageAdapter


class GeminiAdapter(BaseImageAdapter):
    name = "gemini"
    model = "gemini-2.5-flash-image"

    def generate(self, prompt, seed, negative_prompt=None, reference_image_path=None):
        key = env("GEMINI_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY is required")
        neg = str(negative_prompt or "").strip()
        effective_prompt = prompt
        if neg and "avoid:" not in effective_prompt.lower():
            effective_prompt = f"{effective_prompt} Strictly avoid: {neg}."
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}"
        headers = {"x-goog-api-key": key}
        # Retain the old Imagen contract for explicitly configured compatible models.
        if self.model.startswith("imagen-"):
            response = post_json(url + ":predict", {"instances": [{"prompt": effective_prompt}],
                                 "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}}, headers)
            return base64.b64decode(response["predictions"][0]["bytesBase64Encoded"], validate=True)
        parts: list[dict] = [{"text": effective_prompt}]
        if reference_image_path:
            ref = Path(reference_image_path)
            if ref.is_file():
                mime = "image/jpeg" if ref.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
                parts.append(
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(ref.read_bytes()).decode("ascii")}}
                )
        response = post_json(url + ":generateContent", {"contents": [{"parts": parts}],
                             "generationConfig": {"responseModalities": ["TEXT", "IMAGE"],
                                                  "imageConfig": {"aspectRatio": "9:16"}}}, headers)
        for candidate in response.get("candidates", []):
            for part in candidate.get("content", {}).get("parts", []):
                image = part.get("inlineData", {})
                if image.get("mimeType", "").startswith("image/"):
                    return base64.b64decode(image["data"], validate=True)
        raise ValueError("Gemini returned no image")

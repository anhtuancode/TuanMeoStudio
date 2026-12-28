import time
import urllib.error
import urllib.parse
import urllib.request
from phase2_common import env
from .base import BaseImageAdapter


class PollinationsAdapter(BaseImageAdapter):
    name = "pollinations"
    model = "sana"

    def generate(self, prompt, seed, negative_prompt=None):
        api_key = env("POLLINATIONS_API_KEY")
        if api_key:
            self.model = "flux"
            query = urllib.parse.urlencode(
                {"width": 768, "height": 1344, "seed": seed, "model": "flux", "nologo": "true"}
            )
            url = f"https://gen.pollinations.ai/image/{urllib.parse.quote(prompt, safe='')}?{query}"
            headers = {"Accept": "*/*", "Authorization": f"Bearer {api_key}"}
        else:
            query = urllib.parse.urlencode({"width": 768, "height": 1344, "seed": seed, "nologo": "true"})
            url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt, safe='')}?{query}"
            headers = {"Accept": "*/*"}
        request = urllib.request.Request(url, headers=headers)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    if response.headers.get("X-Error-Type"):
                        raise ValueError("Pollinations returned an error image")
                    return response.read()
            except urllib.error.HTTPError as exc:
                if exc.code not in {402, 429, 500, 502, 503, 504} or attempt == 2:
                    raise
                delay = exc.headers.get("Retry-After", "")
                time.sleep(min(120, int(delay)) if delay.isdigit() else (45 if exc.code in {402, 429} else 2**attempt))

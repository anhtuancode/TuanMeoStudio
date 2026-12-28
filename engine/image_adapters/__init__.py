from .auto import AutoImageAdapter
from .cloudflare import CloudflareAdapter
from .pollinations import PollinationsAdapter
from .aihorde import AIHordeAdapter
from .gemini import GeminiAdapter
from .manual import ManualAdapter

ADAPTERS = {cls.name: cls for cls in (AutoImageAdapter, CloudflareAdapter, PollinationsAdapter, AIHordeAdapter, GeminiAdapter, ManualAdapter)}

"""ComfyUI entry point. A1111 / Forge / reForge load scripts/ instead and never import this."""
from .comfy_nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS
from .text_fix import web

# The page script that puts the "Open editor" button on the node. The editor's own files are
# served by a route (see web.register_aiohttp), not from this folder.
WEB_DIRECTORY = "./comfy_web"

try:
    from server import PromptServer
except ImportError:  # imported outside ComfyUI (tests): the node works, the editor has no server
    PromptServer = None
if PromptServer is not None and getattr(PromptServer, "instance", None) is not None:
    web.register_aiohttp(PromptServer.instance.routes)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]

"""Ola map style + tile/sprite/glyph proxy, so the key never reaches the browser (PLAN §2). Owner: agent A."""


async def style() -> dict:
    """Fetch the Ola style JSON; rewrite every api.olamaps.io URL to /api/map/proxy/..."""
    raise NotImplementedError("tiles.style")


async def proxy(path: str, params: dict):
    """Forward to api.olamaps.io/<path> adding api_key; in-memory cache. -> (body bytes, media_type)"""
    raise NotImplementedError("tiles.proxy")

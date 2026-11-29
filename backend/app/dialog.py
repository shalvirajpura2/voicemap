"""Intents, addressee check, answer builders (PLAN §5.6). Owner: agent C."""
from .schemas import TurnReq, TurnResp

INTENTS = ["set_destination", "confirm", "deny", "on_route_check", "next_turn", "flyover_which_way",
           "whats_around", "where_am_i", "eta", "repeat", "change_destination", "stop_navigation",
           "set_language", "quiet", "not_for_me", "unknown"]


def fast_path(text: str):
    """Regex intents for en/hi/gu, no LLM. -> (intent, slots) or None."""
    raise NotImplementedError("dialog.fast_path")


async def handle(req: TurnReq) -> TurnResp:
    """not_for_me -> reply None (silent). LLM failure during NAVIGATING -> not_for_me."""
    raise NotImplementedError("dialog.handle")

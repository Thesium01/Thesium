"""Camada conversacional pronta para anexar ao backend OrientAI.

Contrato HTTP em `contract.py` (espelhado em C#). A visualização simulada vive em
`presentation.build_presentation` e desliga com `CHAT_SIMULATED_RENDER=0`.
"""

from .contract import ChatSuggestion, ChatTurnRequest, ChatTurnResponse
from .presentation import build_presentation, simulated_render_enabled

__all__ = [
    "ChatService",
    "ChatTurnRequest",
    "ChatTurnResponse",
    "ChatSuggestion",
    "build_presentation",
    "simulated_render_enabled",
]


def __getattr__(name: str):
    if name == "ChatService":
        from .service import ChatService

        return ChatService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class AdmCb(CallbackData, prefix="adm"):
    section: str            # goals|top|donation|topics|stats|settings|root
    action: str = "open"    # open|refresh|edit|finish|activate|repin|toggle|new|back|cancel|pick|repost|quiet|save|bind
    id: int = 0             # goal id, binding role, etc.
    extra: str = ""         # optional small string payload


class UserCb(CallbackData, prefix="usr"):
    action: str             # top|donate|back
    id: int = 0

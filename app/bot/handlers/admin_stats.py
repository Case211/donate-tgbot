from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import stats_kb
from app.services.donations import stats_snapshot

router = Router(name="admin_stats")


def _render(snap: dict[str, object]) -> str:
    lines = [
        "📊 <b>Статистика</b>",
        "",
        f"• Всего донатов: <b>{snap['count']}</b>",
        f"• Уникальных донатеров: <b>{snap['donors']}</b>",
        "",
        "<b>По валютам:</b>",
    ]
    totals = snap.get("totals") or {}
    if not totals:
        lines.append("— пока пусто")
    else:
        for cur, total in totals.items():  # type: ignore[assignment]
            fmt = f"{int(round(float(total))):,}".replace(",", " ")
            lines.append(f"• {cur}: <b>{fmt}</b>")
    return "\n".join(lines)


@router.callback_query(AdmCb.filter((F.section == "stats")))
async def show_stats(cb: CallbackQuery, session: AsyncSession) -> None:
    snap = await stats_snapshot(session)
    if cb.message:
        await cb.message.edit_text(_render(snap), reply_markup=stats_kb())
    await cb.answer()

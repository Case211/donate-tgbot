from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import admin_root_kb, fsm_step_kb, settings_kb
from app.db.models import Setting

router = Router(name="admin_settings")


class EditSecret(StatesGroup):
    waiting = State()


async def _get(session: AsyncSession, key: str, default: str = "") -> str:
    row = await session.execute(select(Setting).where(Setting.key == key))
    obj = row.scalar_one_or_none()
    return obj.value if obj and obj.value is not None else default


async def _set(session: AsyncSession, key: str, value: str) -> None:
    row = await session.execute(select(Setting).where(Setting.key == key))
    obj = row.scalar_one_or_none()
    if obj is None:
        session.add(Setting(key=key, value=value))
    else:
        obj.value = value


async def _flags(session: AsyncSession) -> dict[str, bool]:
    return {
        "thank": (await _get(session, "thank_enabled", "1")) == "1",
        "ping": (await _get(session, "ping_enabled", "1")) == "1",
    }


@router.callback_query(AdmCb.filter((F.section == "settings") & (F.action == "open")))
async def open_settings(cb: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    flags = await _flags(session)
    if cb.message:
        await cb.message.edit_text(
            "⚙ <b>Настройки</b>",
            reply_markup=settings_kb(thank=flags["thank"], ping=flags["ping"]),
        )
    await cb.answer()


@router.callback_query(AdmCb.filter((F.section == "settings") & (F.action == "toggle")))
async def toggle_flag(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession) -> None:
    key = "thank_enabled" if callback_data.extra == "thank" else "ping_enabled"
    current = await _get(session, key, "1")
    await _set(session, key, "0" if current == "1" else "1")
    await session.flush()
    flags = await _flags(session)
    if cb.message:
        await cb.message.edit_reply_markup(
            reply_markup=settings_kb(thank=flags["thank"], ping=flags["ping"])
        )
    await cb.answer("Переключено")


@router.callback_query(AdmCb.filter((F.section == "settings") & (F.action == "edit") & (F.extra == "secret")))
async def edit_secret(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(EditSecret.waiting)
    if cb.message:
        await cb.message.edit_text(
            "Отправьте новый Tribute webhook secret в следующем сообщении. "
            "Он будет сохранён в БД и переопределит значение из .env на время работы.",
            reply_markup=fsm_step_kb(),
        )
    await cb.answer()


@router.message(EditSecret.waiting)
async def save_secret(message: Message, state: FSMContext, session: AsyncSession) -> None:
    value = (message.text or "").strip()
    if not value:
        return
    await _set(session, "tribute_webhook_secret", value)
    await state.clear()
    flags = await _flags(session)
    await message.answer(
        "🔑 Secret обновлён.",
        reply_markup=settings_kb(thank=flags["thank"], ping=flags["ping"]),
    )
    try:
        await message.delete()
    except Exception:
        pass

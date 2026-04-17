from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.bot.callback_data import AdmCb
from app.bot.keyboards import admin_root_kb

router = Router(name="admin_entry")


@router.callback_query(AdmCb.filter((F.section == "root") | ((F.section != "") & (F.action == "cancel"))))
async def open_root(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if cb.message:
        await cb.message.edit_text(
            "🛠 <b>Админка</b>\nВыберите раздел.",
            reply_markup=admin_root_kb(),
        )
    await cb.answer()

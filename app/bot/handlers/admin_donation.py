from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import (
    admin_root_kb,
    confirm_kb,
    currency_picker_kb,
    fsm_step_kb,
    goals_picker_kb,
)
from app.bot.publisher import publish_leaderboard, refresh_progress
from app.config import get_settings
from app.services.donations import add_manual
from app.services.goals import list_goals

router = Router(name="admin_donation")


class ManualDonation(StatesGroup):
    goal = State()
    user = State()
    amount = State()
    currency = State()
    confirm = State()


@router.callback_query(AdmCb.filter((F.section == "donation") & (F.action == "open")))
async def open_section(cb: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    goals = await list_goals(session)
    if not goals:
        if cb.message:
            await cb.message.edit_text(
                "Нет ни одной цели — сначала создайте цель в разделе «🎯 Цели».",
                reply_markup=admin_root_kb(),
            )
        await cb.answer()
        return
    await state.set_state(ManualDonation.goal)
    if cb.message:
        await cb.message.edit_text(
            "Выберите цель для ручного доната:",
            reply_markup=goals_picker_kb(goals, action="pick"),
        )
    await cb.answer()


@router.callback_query(ManualDonation.goal, AdmCb.filter((F.section == "donation") & (F.action == "pick")))
async def pick_goal(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext) -> None:
    await state.update_data(goal_id=callback_data.id)
    await state.set_state(ManualDonation.user)
    if cb.message:
        await cb.message.edit_text(
            "Укажите донатера: `@username`, имя или tg id.",
            reply_markup=fsm_step_kb(),
        )
    await cb.answer()


@router.message(ManualDonation.user)
async def donation_user(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    username = None
    display_name = None
    tg_user_id: int | None = None
    if text.startswith("@"):
        username = text.lstrip("@")
    elif text.isdigit():
        tg_user_id = int(text)
    else:
        display_name = text
    await state.update_data(username=username, display_name=display_name, tg_user_id=tg_user_id)
    await state.set_state(ManualDonation.amount)
    await message.answer("Введите сумму (число):", reply_markup=fsm_step_kb())


@router.message(ManualDonation.amount)
async def donation_amount(message: Message, state: FSMContext) -> None:
    try:
        amount = float((message.text or "").replace(" ", "").replace(",", "."))
    except ValueError:
        await message.answer("Не похоже на число. Пример: 5000")
        return
    await state.update_data(amount=amount)
    await state.set_state(ManualDonation.currency)
    await message.answer("Валюта:", reply_markup=currency_picker_kb(["RUB", "USD", "EUR"]))


@router.callback_query(ManualDonation.currency, AdmCb.filter((F.action == "pick")))
async def donation_currency(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext) -> None:
    await state.update_data(currency=callback_data.extra or "RUB")
    data = await state.get_data()
    preview = (
        f"Подтвердите ручной донат:\n\n"
        f"🎯 goal_id={data['goal_id']}\n"
        f"👤 {data.get('username') or data.get('display_name') or data.get('tg_user_id')}\n"
        f"💰 {int(data['amount']):,}".replace(",", " ") + f" {data['currency']}"
    )
    await state.set_state(ManualDonation.confirm)
    if cb.message:
        await cb.message.edit_text(preview, reply_markup=confirm_kb(save_section="donation"))
    await cb.answer()


@router.callback_query(ManualDonation.confirm, AdmCb.filter((F.section == "donation") & (F.action == "save")))
async def donation_save(cb: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot) -> None:
    data = await state.get_data()
    await add_manual(
        session,
        goal_id=data["goal_id"],
        tg_user_id=data.get("tg_user_id"),
        username=data.get("username"),
        display_name=data.get("display_name"),
        amount=float(data["amount"]),
        currency=data["currency"],
        message=None,
    )
    await session.flush()
    chat_id = get_settings().group_chat_id
    try:
        await refresh_progress(bot, session, chat_id)
        await publish_leaderboard(bot, session, chat_id)
    except Exception:
        pass
    await state.clear()
    if cb.message:
        await cb.message.edit_text("✅ Донат сохранён и экраны обновлены.", reply_markup=admin_root_kb())
    await cb.answer("Сохранено")

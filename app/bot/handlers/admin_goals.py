from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import (
    confirm_kb,
    currency_picker_kb,
    fsm_step_kb,
    goal_detail_kb,
    goals_list_kb,
)
from app.bot.publisher import publish_progress, refresh_progress
from app.bot.render import render_progress
from app.config import get_settings
from app.services.goals import (
    GoalDraft,
    activate_goal,
    create_goal,
    finish_goal,
    get_goal,
    list_goals,
)

router = Router(name="admin_goals")


class NewGoal(StatesGroup):
    title = State()
    currency = State()
    target = State()
    starts_at = State()
    ends_at = State()
    description = State()
    donate_url = State()
    confirm = State()


def _parse_date(value: str) -> datetime | None:
    value = value.strip()
    if not value or value == "-":
        return None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "open") & (F.id == 0)))
async def show_list(cb: CallbackQuery, session: AsyncSession) -> None:
    goals = await list_goals(session)
    text = "🎯 <b>Цели</b>" if goals else "🎯 <b>Цели</b>\n\nПока ни одной. Создайте новую."
    if cb.message:
        await cb.message.edit_text(text, reply_markup=goals_list_kb(goals))
    await cb.answer()


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "open") & (F.id != 0)))
async def show_goal(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession) -> None:
    goal = await get_goal(session, callback_data.id)
    if not goal or not cb.message:
        await cb.answer("Цель не найдена", show_alert=True)
        return
    await cb.message.edit_text(render_progress(goal), reply_markup=goal_detail_kb(goal))
    await cb.answer()


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "new")))
async def new_goal(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NewGoal.title)
    if cb.message:
        await cb.message.edit_text(
            "➕ <b>Новая цель</b>\n\nВведите название (например: «На серверы»).",
            reply_markup=fsm_step_kb(),
        )
    await cb.answer()


@router.message(NewGoal.title)
async def goal_title(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    await state.update_data(title=message.text.strip()[:128])
    await state.set_state(NewGoal.currency)
    await message.answer("Выберите валюту:", reply_markup=currency_picker_kb(["RUB", "USD", "EUR"]))


@router.callback_query(NewGoal.currency, AdmCb.filter((F.action == "pick")))
async def goal_currency(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext) -> None:
    await state.update_data(currency=callback_data.extra or "RUB")
    await state.set_state(NewGoal.target)
    if cb.message:
        await cb.message.edit_text(
            "Введите сумму цели (целое число, например: 300000):",
            reply_markup=fsm_step_kb(),
        )
    await cb.answer()


@router.message(NewGoal.target)
async def goal_target(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    try:
        value = float(message.text.replace(" ", "").replace(",", "."))
    except ValueError:
        await message.answer("Не понял сумму. Введите число, например `300000`.")
        return
    await state.update_data(target=value)
    await state.set_state(NewGoal.starts_at)
    await message.answer(
        "Дата начала в формате ДД.ММ.ГГГГ (или `-` чтобы пропустить):",
        reply_markup=fsm_step_kb(),
    )


@router.message(NewGoal.starts_at)
async def goal_starts(message: Message, state: FSMContext) -> None:
    await state.update_data(starts_at=(_parse_date(message.text or "") .isoformat() if _parse_date(message.text or "") else None))
    await state.set_state(NewGoal.ends_at)
    await message.answer(
        "Дата окончания в формате ДД.ММ.ГГГГ (или `-`):",
        reply_markup=fsm_step_kb(),
    )


@router.message(NewGoal.ends_at)
async def goal_ends(message: Message, state: FSMContext) -> None:
    await state.update_data(ends_at=(_parse_date(message.text or "").isoformat() if _parse_date(message.text or "") else None))
    await state.set_state(NewGoal.description)
    await message.answer(
        "Краткое описание (или `-`):",
        reply_markup=fsm_step_kb(),
    )


@router.message(NewGoal.description)
async def goal_description(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(description=None if text in ("", "-") else text)
    await state.set_state(NewGoal.donate_url)
    await message.answer(
        "Ссылка на Tribute (URL) — по ней будет кнопка «💸 Тоже скинуться». Или `-`:",
        reply_markup=fsm_step_kb(),
    )


@router.message(NewGoal.donate_url)
async def goal_donate_url(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    donate_url = None if text in ("", "-") else text
    await state.update_data(donate_url=donate_url)
    data = await state.get_data()
    preview = (
        f"Подтвердите:\n\n"
        f"🎯 <b>{data['title']}</b>\n"
        f"💱 {data['currency']} • {int(data['target']):,}".replace(",", " ")
        + "\n"
        f"📅 {data.get('starts_at') or '—'} → {data.get('ends_at') or '—'}\n"
        f"🐸 {data.get('description') or '—'}\n"
        f"🔗 {data.get('donate_url') or '—'}"
    )
    await state.set_state(NewGoal.confirm)
    await message.answer(preview, reply_markup=confirm_kb(save_section="goals"))


@router.callback_query(NewGoal.confirm, AdmCb.filter((F.section == "goals") & (F.action == "save")))
async def goal_save(cb: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot) -> None:
    data = await state.get_data()
    draft = GoalDraft(
        title=data["title"],
        currency=data["currency"],
        target_amount=float(data["target"]),
        starts_at=datetime.fromisoformat(data["starts_at"]) if data.get("starts_at") else None,
        ends_at=datetime.fromisoformat(data["ends_at"]) if data.get("ends_at") else None,
        description=data.get("description"),
        donate_url=data.get("donate_url"),
    )
    goal = await create_goal(session, draft)
    await activate_goal(session, goal.id)
    await session.flush()

    try:
        await publish_progress(bot, session, goal, get_settings().group_chat_id)
        msg = "Цель создана, активирована и запинена в топике progress."
    except Exception as exc:
        msg = f"Цель создана, но запинить не удалось: {exc}"

    await state.clear()
    if cb.message:
        goals = await list_goals(session)
        await cb.message.edit_text(f"✅ {msg}", reply_markup=goals_list_kb(goals))
    await cb.answer("Сохранено")


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "activate")))
async def on_activate(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, bot: Bot) -> None:
    await activate_goal(session, callback_data.id)
    await session.flush()
    await refresh_progress(bot, session, get_settings().group_chat_id)
    goal = await get_goal(session, callback_data.id)
    if goal and cb.message:
        await cb.message.edit_text(render_progress(goal), reply_markup=goal_detail_kb(goal))
    await cb.answer("Активно")


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "finish")))
async def on_finish(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession) -> None:
    await finish_goal(session, callback_data.id)
    await session.flush()
    goal = await get_goal(session, callback_data.id)
    if goal and cb.message:
        await cb.message.edit_text(render_progress(goal), reply_markup=goal_detail_kb(goal))
    await cb.answer("Завершено")


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "repin")))
async def on_repin(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, bot: Bot) -> None:
    goal = await get_goal(session, callback_data.id)
    if not goal:
        await cb.answer("Не найдено", show_alert=True)
        return
    goal.progress_message_id = None
    await publish_progress(bot, session, goal, get_settings().group_chat_id)
    if cb.message:
        await cb.message.edit_text(render_progress(goal), reply_markup=goal_detail_kb(goal))
    await cb.answer("Перепинено")


@router.callback_query(AdmCb.filter((F.section == "goals") & (F.action == "edit")))
async def on_edit_stub(cb: CallbackQuery) -> None:
    await cb.answer("Редактирование — в следующей версии. Пока можно создать новую цель.", show_alert=True)

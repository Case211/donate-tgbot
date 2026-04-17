from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import AdmCb
from app.bot.keyboards import topics_kb
from app.config import get_settings
from app.db.models import TopicBinding

router = Router(name="admin_topics")


class BindTopic(StatesGroup):
    waiting = State()


async def _current(session: AsyncSession, chat_id: int) -> dict[str, int | None]:
    rows = await session.execute(select(TopicBinding).where(TopicBinding.chat_id == chat_id))
    bindings = {b.role: b.thread_id for b in rows.scalars()}
    return {
        "progress": bindings.get("progress"),
        "patrons": bindings.get("patrons"),
    }


def _render_status(current: dict[str, int | None]) -> str:
    lines = ["🔗 <b>Привязка топиков</b>", ""]
    for role in ("progress", "patrons"):
        tid = current.get(role)
        lines.append(f"• <b>{role}</b>: {'thread ' + str(tid) if tid else '— не задано'}")
    lines.append("\nНажмите «Привязать», затем перешлите сюда любое сообщение из нужного топика.")
    return "\n".join(lines)


@router.callback_query(AdmCb.filter((F.section == "topics") & (F.action == "open")))
async def open_topics(cb: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    status = await _current(session, get_settings().group_chat_id)
    if cb.message:
        await cb.message.edit_text(_render_status(status), reply_markup=topics_kb())
    await cb.answer()


@router.callback_query(AdmCb.filter((F.section == "topics") & (F.action == "bind")))
async def start_bind(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext) -> None:
    role = callback_data.extra or "progress"
    await state.set_state(BindTopic.waiting)
    await state.update_data(role=role)
    if cb.message:
        await cb.message.edit_text(
            f"Перешлите сюда любое сообщение из нужного топика, чтобы привязать роль <b>{role}</b>.",
            reply_markup=topics_kb(),
        )
    await cb.answer()


@router.message(BindTopic.waiting)
async def receive_forward(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    role = data.get("role", "progress")
    settings = get_settings()

    fwd_chat = message.forward_from_chat
    fwd_thread = message.forward_from_message_id  # not used; we need thread id

    # Preferred path: message was forwarded from the group; we read chat/thread from the forward origin.
    src_chat_id: int | None = fwd_chat.id if fwd_chat else None
    src_thread_id: int | None = None

    if fwd_chat and message.message_thread_id is not None:
        src_thread_id = message.message_thread_id

    # Fallback: if forwarded as message from channel/group with reply_to info inside, Telegram's
    # `is_topic_message` + `message_thread_id` are set on the *forwarded* original — we can inspect
    # the serialized forward origin.
    if src_thread_id is None:
        origin = getattr(message, "forward_origin", None)
        thread_id = getattr(origin, "message_thread_id", None) if origin else None
        if thread_id:
            src_thread_id = int(thread_id)

    if src_chat_id is None or src_chat_id != settings.group_chat_id:
        await message.answer(
            "Это сообщение не из целевой группы. Убедитесь, что переслали из группы, "
            f"у которой <code>chat_id={settings.group_chat_id}</code>."
        )
        return
    if src_thread_id is None:
        await message.answer(
            "Не удалось определить message_thread_id. Пересылайте именно из топика форума."
        )
        return

    row = await session.execute(
        select(TopicBinding).where(
            TopicBinding.chat_id == settings.group_chat_id,
            TopicBinding.role == role,
        )
    )
    binding = row.scalar_one_or_none()
    if binding is None:
        binding = TopicBinding(chat_id=settings.group_chat_id, role=role, thread_id=src_thread_id)
        session.add(binding)
    else:
        binding.thread_id = src_thread_id
        binding.leaderboard_message_id = None

    await session.flush()
    await state.clear()
    status = await _current(session, settings.group_chat_id)
    await message.answer(
        f"✅ Роль <b>{role}</b> привязана к thread <code>{src_thread_id}</code>.\n\n"
        + _render_status(status),
        reply_markup=topics_kb(),
    )

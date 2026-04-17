from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.bot.callback_data import AdmCb, UserCb
from app.db.models import Goal


def welcome_kb(*, donate_url: str | None, is_admin: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if donate_url:
        kb.button(text="💸 Поддержать", url=donate_url)
    kb.button(text="🏆 Топ меценатов", callback_data=UserCb(action="top").pack())
    if is_admin:
        kb.button(text="🛠 Админка", callback_data=AdmCb(section="root").pack())
    kb.adjust(1)
    return kb.as_markup()


def progress_kb(donate_url: str | None, currency: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if donate_url:
        kb.button(text="💸 Тоже скинуться", url=donate_url)
    kb.button(text=f"✓ {currency.upper()}", callback_data=UserCb(action="noop").pack())
    kb.adjust(1, 1)
    return kb.as_markup()


def leaderboard_kb(donate_url: str | None) -> InlineKeyboardMarkup | None:
    if not donate_url:
        return None
    kb = InlineKeyboardBuilder()
    kb.button(text="💸 Тоже скинуться", url=donate_url)
    return kb.as_markup()


# --- admin ---


def admin_root_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🎯 Цели", callback_data=AdmCb(section="goals").pack())
    kb.button(text="🏆 Топ", callback_data=AdmCb(section="top").pack())
    kb.button(text="➕ Донат", callback_data=AdmCb(section="donation").pack())
    kb.button(text="🔗 Топики", callback_data=AdmCb(section="topics").pack())
    kb.button(text="📊 Статистика", callback_data=AdmCb(section="stats").pack())
    kb.button(text="⚙ Настройки", callback_data=AdmCb(section="settings").pack())
    kb.adjust(2, 2, 2)
    return kb.as_markup()


def back_cancel_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.button(text="✖ Отмена", callback_data=AdmCb(section="root", action="cancel").pack())
    kb.adjust(2)
    return kb.as_markup()


def fsm_step_kb(*, cancel_to: str = "root") -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="goals", action="back").pack())
    kb.button(text="✖ Отмена", callback_data=AdmCb(section=cancel_to, action="cancel").pack())
    kb.adjust(2)
    return kb.as_markup()


def goals_list_kb(goals: list[Goal]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for goal in goals:
        badge = {"active": "🟢", "draft": "⚪", "finished": "🏁"}.get(goal.status, "•")
        kb.button(
            text=f"{badge} {goal.title[:28]}",
            callback_data=AdmCb(section="goals", action="open", id=goal.id).pack(),
        )
    kb.button(text="➕ Новая цель", callback_data=AdmCb(section="goals", action="new").pack())
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.adjust(1)
    return kb.as_markup()


def goal_detail_kb(goal: Goal) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if goal.status != "active":
        kb.button(text="▶ Активировать", callback_data=AdmCb(section="goals", action="activate", id=goal.id).pack())
    kb.button(text="✏ Редактировать", callback_data=AdmCb(section="goals", action="edit", id=goal.id).pack())
    kb.button(text="📌 Перепинить", callback_data=AdmCb(section="goals", action="repin", id=goal.id).pack())
    if goal.status != "finished":
        kb.button(text="🏁 Завершить", callback_data=AdmCb(section="goals", action="finish", id=goal.id).pack())
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="goals").pack())
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def top_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Обновить", callback_data=AdmCb(section="top", action="refresh").pack())
    kb.button(text="📤 Перепостить", callback_data=AdmCb(section="top", action="repost").pack())
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.adjust(2, 1)
    return kb.as_markup()


def topics_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📍 Привязать: progress", callback_data=AdmCb(section="topics", action="bind", extra="progress").pack())
    kb.button(text="📍 Привязать: patrons", callback_data=AdmCb(section="topics", action="bind", extra="patrons").pack())
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.adjust(1)
    return kb.as_markup()


def goals_picker_kb(goals: list[Goal], *, action: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for goal in goals:
        kb.button(
            text=f"{goal.title[:28]} · {goal.currency}",
            callback_data=AdmCb(section="donation", action=action, id=goal.id).pack(),
        )
    kb.button(text="✖ Отмена", callback_data=AdmCb(section="root", action="cancel").pack())
    kb.adjust(1)
    return kb.as_markup()


def currency_picker_kb(options: list[str]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for cur in options:
        kb.button(
            text=cur,
            callback_data=AdmCb(section="goals", action="pick", extra=cur).pack(),
        )
    kb.button(text="✖ Отмена", callback_data=AdmCb(section="root", action="cancel").pack())
    kb.adjust(len(options), 1)
    return kb.as_markup()


def confirm_kb(*, save_section: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Сохранить", callback_data=AdmCb(section=save_section, action="save").pack())
    kb.button(text="✖ Отмена", callback_data=AdmCb(section="root", action="cancel").pack())
    kb.adjust(2)
    return kb.as_markup()


def stats_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄", callback_data=AdmCb(section="stats", action="refresh").pack())
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.adjust(2)
    return kb.as_markup()


def settings_kb(*, thank: bool, ping: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(
        text=f"🙏 Благодарить в чате: {'вкл' if thank else 'выкл'}",
        callback_data=AdmCb(section="settings", action="toggle", extra="thank").pack(),
    )
    kb.button(
        text=f"🔔 Пинговать на новый донат: {'вкл' if ping else 'выкл'}",
        callback_data=AdmCb(section="settings", action="toggle", extra="ping").pack(),
    )
    kb.button(
        text="🔑 Обновить Tribute secret",
        callback_data=AdmCb(section="settings", action="edit", extra="secret").pack(),
    )
    kb.button(text="⬅ Назад", callback_data=AdmCb(section="root").pack())
    kb.adjust(1)
    return kb.as_markup()

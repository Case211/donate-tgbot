from __future__ import annotations

from datetime import datetime
from html import escape

from app.db.models import Donation, Donor, Goal
from app.services.donations import DonorTotal

PROGRESS_BAR_CELLS = 20
PROGRESS_FILLED = "━"
PROGRESS_EMPTY = "─"

CURRENCY_SYMBOLS = {"RUB": "₽", "USD": "$", "EUR": "€"}

_MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def _fmt_amount(amount: float) -> str:
    return f"{int(round(amount)):,}".replace(",", " ")


def _fmt_money(amount: float, currency: str) -> str:
    sym = CURRENCY_SYMBOLS.get(currency.upper())
    return f"{_fmt_amount(amount)} {sym}" if sym else f"{_fmt_amount(amount)} {currency.upper()}"


def _fmt_date(dt: datetime | None) -> str:
    return dt.strftime("%d.%m.%Y") if dt else "—"


def progress_bar(pct: int, cells: int = PROGRESS_BAR_CELLS) -> str:
    pct = max(0, min(100, pct))
    filled = round(pct / 100 * cells)
    return f"⟨{PROGRESS_FILLED * filled}{PROGRESS_EMPTY * (cells - filled)}⟩ {pct} %"


def render_progress(goal: Goal) -> str:
    pct = 0
    if goal.target_amount:
        # floor so we don't show 100 % until the goal is actually reached.
        pct = int(float(goal.collected_amount_cached) / float(goal.target_amount) * 100)
        pct = max(0, min(100, pct))

    lines = [progress_bar(pct), ""]
    lines.append(f"🎯 Цель: <b>{_fmt_money(float(goal.target_amount), goal.currency)}</b>")
    lines.append(f"💰 Собрано: <b>{_fmt_money(float(goal.collected_amount_cached), goal.currency)}</b>")
    if goal.description:
        lines.append(f"🐸 {escape(goal.description)}")
    if goal.starts_at or goal.ends_at:
        lines.append(f"📅 {_fmt_date(goal.starts_at)} — {_fmt_date(goal.ends_at)}")
    return "\n".join(lines)


def _donor_label(donor: Donor) -> str:
    if donor.username:
        return donor.username
    if donor.display_name:
        return donor.display_name
    if donor.tg_user_id:
        return f"id{donor.tg_user_id}"
    return "гость"


def render_leaderboard(
    totals_by_currency: dict[str, list[DonorTotal]],
    *,
    footer: str | None = None,
) -> str:
    lines = ["🏆 <b>ТОП МЕЦЕНАТОВ</b> 🏆", ""]
    if not any(totals_by_currency.values()):
        lines.append("Пока пусто — будь первым! 🐾")
        if footer:
            lines += ["", footer]
        return "\n".join(lines)

    for currency, entries in totals_by_currency.items():
        if not entries:
            continue
        lines.append(f"🏰 <b>{currency.upper()}</b>")
        lines.append("━━━━━━━━━━━━━━━━")
        for idx, dt in enumerate(entries, start=1):
            prefix = _MEDALS.get(idx, f"{idx}.")
            name = escape(_donor_label(dt.donor))
            lines.append(f"{prefix} {name} — {_fmt_amount(dt.amount)}")
        lines.append("")

    lines.append(footer or "😇 Спасибо за поддержку проекта!\n🐸 Без Вас не было бы Бедолаги)")
    return "\n".join(lines)


def render_thank_you(donor: Donor, donation: Donation) -> str:
    name = escape(_donor_label(donor))
    return (
        f"🙏 Спасибо, <b>{name}</b> — +{_fmt_money(float(donation.amount), donation.currency)}!"
    )

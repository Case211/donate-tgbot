from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.bot.render import progress_bar, render_leaderboard, render_progress
from app.db.models import Donor, Goal
from app.services.donations import DonorTotal


def test_progress_bar_0_and_100() -> None:
    assert progress_bar(0).endswith("0 %")
    assert progress_bar(100).endswith("100 %")
    assert progress_bar(79).endswith("79 %")


def test_progress_bar_cells_count() -> None:
    for pct in (0, 25, 50, 79, 100):
        s = progress_bar(pct)
        body = s.split("⟨", 1)[1].split("⟩", 1)[0]
        assert len(body) == 20


def test_render_progress_shape() -> None:
    goal = Goal(
        id=1,
        title="Serverа",
        description="На летний отпуск команде",
        currency="RUB",
        target_amount=Decimal("300000"),
        collected_amount_cached=Decimal("239736"),
        starts_at=datetime(2026, 3, 3, tzinfo=timezone.utc),
        ends_at=datetime(2026, 6, 1, tzinfo=timezone.utc),
        status="active",
    )
    text = render_progress(goal)
    assert "79 %" in text
    assert "300 000" in text
    assert "239 736" in text
    assert "03.03.2026" in text
    assert "01.06.2026" in text


def _donor(username: str) -> Donor:
    return Donor(id=hash(username) & 0xFFFF, username=username)


def test_render_leaderboard_has_medals_and_currency_block() -> None:
    data = {
        "RUB": [
            DonorTotal(donor=_donor("avoqz"), amount=100000.0),
            DonorTotal(donor=_donor("meincain"), amount=40500.0),
            DonorTotal(donor=_donor("antonmed1999"), amount=27361.0),
            DonorTotal(donor=_donor("artasolovev"), amount=15000.0),
        ],
    }
    text = render_leaderboard(data)
    assert "ТОП МЕЦЕНАТОВ" in text
    assert "RUB" in text
    assert "🥇" in text and "🥈" in text and "🥉" in text
    assert "4. artasolovev" in text
    assert "100 000" in text


def test_render_leaderboard_empty() -> None:
    text = render_leaderboard({"RUB": []})
    assert "Пока пусто" in text

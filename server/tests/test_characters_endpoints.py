"""Handler-level tests for the puzzle endpoints.

The route handlers are awaited directly with a fake session (via asyncio.run),
so these exercise the real wiring — schedule lookup, answer selection, scoring,
error paths — without a database, an event-loop plugin, or an HTTP client.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.constants import CLASSIC_MAX_GUESSES, LAUNCH_DATE
from app.models import Character
from app.routers.classic import guess, reveal, today
from app.schemas import ClassicGuessRequest, RevealRequest
from app.services.compare import classic_feedback
from app.services.scheduling import get_puzzle_for_date


def _char(id_: int, name: str, **kw) -> Character:
    base = dict(
        gender="Female",
        role="Playable",
        weapon="Staff",
        element=["Fire"],
        act_introduced=1,
        category="Human",
        affiliation=["Expedition 33"],
        zone="Lumière",
    )
    return Character(id=id_, name=name, **{**base, **kw})


ROSTER = [
    _char(1, "Gustave", gender="Male", role="Playable", weapon="Sword & Pistol", element=["Lightning"]),
    _char(2, "Maelle", role="Playable", weapon="Rapier", element=["Fire", "Void"], category="Painted Human", zone="Lumière"),
    _char(3, "Lune", role="Playable", weapon="Elemental Magic", element=["Fire", "Ice"]),
    _char(4, "Sciel", role="Playable", weapon="Scythe", element=["Light", "Dark"], zone="Stone Wave Cliffs"),
]


class _Scalars:
    def __init__(self, items):
        self._items = items

    def all(self):
        return list(self._items)


class FakeSession:
    """Minimal stand-in for AsyncSession — only `scalars().all()` is used."""

    def __init__(self, characters):
        self._characters = characters

    async def scalars(self, *args, **kwargs):
        return _Scalars(self._characters)


def run(coro):
    return asyncio.run(coro)


def _todays_answer(characters) -> Character:
    names = tuple(c.name for c in characters)
    name, _ = get_puzzle_for_date(
        datetime.now(timezone.utc).date(), names, salt="classic"
    )
    return next(c for c in characters if c.name == name)


def test_today_lists_all_characters_and_hides_answer():
    resp = run(today(db=FakeSession(ROSTER)))
    assert len(resp.characters) == len(ROSTER)
    assert resp.puzzle_number >= 1
    # The schema structurally cannot leak the answer.
    assert "answer" not in resp.model_dump()


def _freeze_today(monkeypatch, target):
    """Pin the router's UTC 'today' so date-relative behavior is deterministic
    (the yesterday lookup flips at LAUNCH_DATE, and wall-clock tests would
    change meaning as real days pass)."""

    class _Frozen:
        @staticmethod
        def now(tz=None):
            return datetime(target.year, target.month, target.day, 12, tzinfo=tz)

    monkeypatch.setattr("app.routers.classic.datetime", _Frozen)


def test_today_includes_yesterday(monkeypatch):
    _freeze_today(monkeypatch, LAUNCH_DATE + timedelta(days=32))
    resp = run(today(db=FakeSession(ROSTER)))
    assert resp.yesterday is not None
    assert resp.yesterday.name in {c.name for c in ROSTER}


def test_today_launch_day_has_no_yesterday(monkeypatch):
    # Puzzle #1 has no predecessor by design (PuzzleNotYetAvailable -> None).
    _freeze_today(monkeypatch, LAUNCH_DATE)
    resp = run(today(db=FakeSession(ROSTER)))
    assert resp.yesterday is None


def test_today_503_when_no_characters():
    with pytest.raises(HTTPException) as exc:
        run(today(db=FakeSession([])))
    assert exc.value.status_code == 503


def test_guess_correct_is_all_match():
    answer = _todays_answer(ROSTER)
    resp = run(guess(ClassicGuessRequest(character_id=answer.id), db=FakeSession(ROSTER)))
    assert resp.is_correct is True
    assert all(v == "match" for v in resp.feedback.model_dump().values())


def test_guess_incorrect_matches_pure_feedback():
    answer = _todays_answer(ROSTER)
    other = next(c for c in ROSTER if c.id != answer.id)
    resp = run(guess(ClassicGuessRequest(character_id=other.id), db=FakeSession(ROSTER)))
    assert resp.is_correct is False
    assert resp.guess.id == other.id
    assert resp.feedback.model_dump() == classic_feedback(other, answer).model_dump()


def test_guess_unknown_id_is_400():
    with pytest.raises(HTTPException) as exc:
        run(guess(ClassicGuessRequest(character_id=9999), db=FakeSession(ROSTER)))
    assert exc.value.status_code == 400


def test_reveal_solved_returns_answer():
    answer = _todays_answer(ROSTER)
    resp = run(reveal(RevealRequest(guess_ids=[answer.id]), db=FakeSession(ROSTER)))
    assert resp.id == answer.id
    assert resp.name == answer.name


def test_reveal_incomplete_is_403():
    answer = _todays_answer(ROSTER)
    wrong = next(c for c in ROSTER if c.id != answer.id)
    # empty, a single wrong guess, and padding with dupes/garbage all stay locked.
    for ids in ([], [wrong.id], [wrong.id, wrong.id, 999999]):
        with pytest.raises(HTTPException) as exc:
            run(reveal(RevealRequest(guess_ids=ids), db=FakeSession(ROSTER)))
        assert exc.value.status_code == 403


def test_reveal_loss_unlocks_with_max_distinct_guesses():
    # MAX (6) exceeds the shared 4-character ROSTER, so build one large enough to
    # make MAX distinct wrong guesses without landing on the answer.
    roster = [_char(i, f"E{i}") for i in range(1, CLASSIC_MAX_GUESSES + 2)]
    answer = _todays_answer(roster)
    wrong_ids = [c.id for c in roster if c.id != answer.id][:CLASSIC_MAX_GUESSES]
    resp = run(reveal(RevealRequest(guess_ids=wrong_ids), db=FakeSession(roster)))
    assert resp.id == answer.id


def test_display_name_is_what_players_see(monkeypatch):
    # display_name replaces name in every character payload: the roster list,
    # yesterday's answer, a guess echo and the reveal. Fresh instances, so the
    # shared ROSTER stays untouched.
    day = LAUNCH_DATE + timedelta(days=10)
    _freeze_today(monkeypatch, day)
    roster = [
        _char(1, "Renoir", display_name="Painted Renoir"),
        _char(2, "Renoir Dessendre"),
        _char(3, "Lune"),
    ]
    names = tuple(c.name for c in roster)

    resp = run(today(db=FakeSession(roster)))
    assert {c.id: c.name for c in resp.characters} == {
        1: "Painted Renoir",
        2: "Renoir Dessendre",
        3: "Lune",
    }
    y_name, _ = get_puzzle_for_date(day - timedelta(days=1), names, salt="classic")
    assert resp.yesterday.name == next(c.label for c in roster if c.name == y_name)

    echoed = run(guess(ClassicGuessRequest(character_id=1), db=FakeSession(roster)))
    assert echoed.guess.name == "Painted Renoir"

    a_name, _ = get_puzzle_for_date(day, names, salt="classic")
    answer = next(c for c in roster if c.name == a_name)
    revealed = run(reveal(RevealRequest(guess_ids=[answer.id]), db=FakeSession(roster)))
    assert revealed.name == answer.label


def test_display_name_does_not_move_the_schedule(monkeypatch):
    # The schedule must key on the frozen identity `name`, never on the label
    # players see. "Zed" shown as "Alpha" sorts last by name but first by label,
    # so keying on labels would pick a different character on this day.
    roster = [
        _char(1, "Brin"),
        _char(2, "Cato"),
        _char(3, "Dara"),
        _char(4, "Zed", display_name="Alpha"),
    ]
    day = LAUNCH_DATE + timedelta(days=3)
    by_name, _ = get_puzzle_for_date(day, tuple(c.name for c in roster), salt="classic")
    by_label, _ = get_puzzle_for_date(day, tuple(c.label for c in roster), salt="classic")
    label_pick = next(c for c in roster if c.label == by_label)
    assert label_pick.name != by_name  # the test only bites if the two differ

    _freeze_today(monkeypatch, day)
    answer = next(c for c in roster if c.name == by_name)
    right = run(guess(ClassicGuessRequest(character_id=answer.id), db=FakeSession(roster)))
    wrong = run(guess(ClassicGuessRequest(character_id=label_pick.id), db=FakeSession(roster)))
    assert right.is_correct is True
    assert wrong.is_correct is False

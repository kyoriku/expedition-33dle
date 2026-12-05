"""Seed handling of characters' optional display_name.

display_name is how a character's shown name changes without a membership
change (`name` stays the identity and the schedule's input), so the seed must
validate it before any write and must actually write it on re-runs. Same
no-DB approach as test_seed_guard: pure validator calls, plus a fake
connection that captures the upsert statement.
"""

import asyncio

import pytest
from sqlalchemy.dialects import postgresql

from app.models import Character
from scripts.seed import CHARACTERS, upsert_characters, validate_characters


def _row(name, **kw):
    base = dict(
        name=name,
        display_name=None,
        gender="Male",
        role="Boss",
        weapon="Sword",
        element=[],
        act_introduced=1,
        category="Human",
        affiliation=["Independent"],
        zone="Lumière",
        image=None,
    )
    return {**base, **kw}


class FakeResult:
    def all(self):
        return []


class FakeConn:
    """Captures executed statements; the upsert's RETURNING rows come back empty."""

    def __init__(self):
        self.executed = []

    async def execute(self, stmt):
        self.executed.append(stmt)
        return FakeResult()


# --- committed data -------------------------------------------------------


def test_committed_characters_pass_validation():
    # A bad display_name in characters.json fails here, in CI, instead of
    # aborting the deploy's predeploy seed.
    validate_characters(CHARACTERS)


def test_every_committed_row_carries_display_name():
    # pg_insert().values() needs one column set across all rows of a multi-row
    # VALUES clause, so the loader defaults the optional key to None.
    assert all("display_name" in r for r in CHARACTERS)


# --- validator ------------------------------------------------------------


def test_display_name_is_optional():
    validate_characters([_row("Renoir"), _row("Clea", display_name="Painted Clea")])


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        " Painted Clea",
        "Painted Clea ",
        7,
        "x" * 65,
        "\u200b",  # zero-width space only: looks blank in the dropdown
        "\ufeffPainted Clea",  # leading byte-order mark
        "Painted\u00a0Clea",  # internal no-break space
        "Painted\nClea",
        "E\u0301ve\u0302que",  # NFD: renders like the NFC name but compares unequal
    ],
)
def test_malformed_display_name_is_rejected(bad):
    with pytest.raises(ValueError, match="display_name"):
        validate_characters([_row("Clea", display_name=bad)])


def test_misspelled_key_is_rejected():
    # The multi-row upsert takes its columns from the first row, so a misspelled
    # key on any later row would otherwise be dropped without an error.
    with pytest.raises(ValueError, match="unknown field"):
        validate_characters([_row("Renoir"), _row("Verso", displayName="Painted Verso")])


def test_display_name_equal_to_name_is_rejected():
    with pytest.raises(ValueError, match="equals name"):
        validate_characters([_row("Clea", display_name="Clea")])


@pytest.mark.parametrize(
    "rows",
    [
        # a display name that matches another entry's shown name
        [_row("Renoir Dessendre"), _row("Renoir", display_name="Renoir Dessendre")],
        # two display names that differ only in case
        [_row("Renoir", display_name="Painted"), _row("Clea", display_name="painted")],
        # a look-alike that only NFKC folds together (fullwidth R)
        [_row("Renoir"), _row("Clea", display_name="\uff32enoir")],
    ],
)
def test_duplicate_shown_name_is_rejected(rows):
    with pytest.raises(ValueError, match="players would see"):
        validate_characters(rows)


# --- upsert ---------------------------------------------------------------


def test_upsert_updates_every_column_but_the_identity():
    # ON CONFLICT DO UPDATE must SET every column except id and name. A column
    # missing from it is written on first insert and never again, so editing it
    # in the JSON would silently change nothing in production. This is what
    # keeps display_name (and any future column) editable live.
    conn = FakeConn()
    asyncio.run(upsert_characters(conn))
    (stmt,) = conn.executed
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    update_clause = sql.split("DO UPDATE SET", 1)[1]
    expected = {c.name for c in Character.__table__.columns} - {"id", "name"}
    missing = {c for c in expected if f"{c} = excluded.{c}" not in update_clause}
    assert not missing, f"upsert never updates: {sorted(missing)}"

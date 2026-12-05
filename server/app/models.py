from __future__ import annotations

from typing import Optional

from sqlalchemy import Integer, String, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Character(Base):
    """A guessable character that can also be a daily answer."""

    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    # Player-facing override for `name`. `name` is the frozen identity and the
    # daily schedule's input, so renaming it reshuffles every answer; set this
    # instead to change what players see. Served as CharacterRead.name through
    # `label`; NULL shows `name`.
    display_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    gender: Mapped[str] = mapped_column(String(16))  # male | female | unknown
    role: Mapped[str] = mapped_column(String(64))  # class/role; avoids `class` keyword
    weapon: Mapped[str] = mapped_column(String(64))
    element: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default="{}"
    )
    act_introduced: Mapped[int] = mapped_column(Integer)  # 1 | 2 | 3
    category: Mapped[str] = mapped_column(String(32), server_default="Unknown")
    affiliation: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), nullable=False, server_default="{}"
    )
    # Closed set of in-game zones; backfilled NOT NULL with an "Unknown" default.
    zone: Mapped[str] = mapped_column(String(64), server_default="Unknown")
    # Portrait filename served from client/public/portraits/<image>; nullable so
    # the UI falls back to a monogram when art is missing.
    image: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    @hybrid_property
    def label(self) -> str:
        """What players see: display_name when set, otherwise name."""
        return self.display_name or self.name

    @label.inplace.expression
    @classmethod
    def _label_expression(cls):
        return func.coalesce(cls.display_name, cls.name)


class Picto(Base):
    """A guessable Picto for the Pictos daily-puzzle mode."""

    __tablename__ = "pictos"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)  # unique => unique index
    type: Mapped[str] = mapped_column(String(16))  # Offensive | Defensive | Support
    # Set-comparison field, like Character.affiliation; room to evolve without a migration.
    stats: Mapped[list[str]] = mapped_column(
        ARRAY(String(8)), nullable=False, server_default="{}"
    )
    lumina_cost: Mapped[int] = mapped_column(Integer)
    effect_category: Mapped[str] = mapped_column(String(32))  # one of 10 closed values
    source: Mapped[str] = mapped_column(String(16))  # categorical: 5 distinct values
    zone_obtained: Mapped[str] = mapped_column(String(64))  # str, not enum: room for DLC
    act_introduced: Mapped[int] = mapped_column(Integer)  # 1 | 2 | 3
    # Icon filename served from client/public/pictos/<image>; nullable so the UI
    # falls back to a monogram when art is missing. Pictos may share an icon file.
    image: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class Weapon(Base):
    """A guessable Weapon for the Weapons daily-puzzle mode."""

    __tablename__ = "weapons"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)  # unique => unique index
    # Set-comparison field, like scaling_stats; Gustave & Verso are two wielders
    # who share weapons, so a shared weapon carries both names.
    wielder: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), nullable=False, server_default="{}"
    )
    element: Mapped[str] = mapped_column(String(16))  # 8 closed values (scalar, not a set)
    max_power: Mapped[int] = mapped_column(Integer)
    # Set-comparison field, like Picto.stats; 1–2 values, order not meaningful.
    scaling_stats: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), nullable=False, server_default="{}"
    )
    source: Mapped[str] = mapped_column(String(16))  # categorical: 6 distinct values
    act_introduced: Mapped[int] = mapped_column(Integer)  # 1 | 2 | 3
    # Filename served from client/public/weapons/<image>; nullable so the UI falls
    # back to a monogram when art is missing (mirrors Picto.image / Character.image).
    image: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class Boss(Base):
    """A guessable Boss for the Bosses daily-puzzle mode."""

    __tablename__ = "bosses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)  # unique => unique index
    # Set-comparison fields, like Weapon.scaling_stats; 0+ elements (may be empty).
    weakness: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), nullable=False, server_default="{}"
    )
    resistance: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), nullable=False, server_default="{}"
    )
    category: Mapped[str] = mapped_column(String(32))  # 6 closed values (scalar)
    location: Mapped[str] = mapped_column(String(64))  # str, not enum: free-form zone
    encounter: Mapped[str] = mapped_column(String(16))  # Required | Optional
    act_introduced: Mapped[int] = mapped_column(Integer)  # 1 | 2 | 3
    # Filename served from client/public/bosses/<image>; nullable so the UI falls
    # back to a monogram when art is missing (mirrors the other modes' image).
    image: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

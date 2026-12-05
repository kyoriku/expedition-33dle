"""character display_name

Revision ID: 6ad5a5bd86bb
Revises: e600e40823b7
Create Date: 2026-12-05 22:30:29.086995

Adds characters.display_name, a nullable player-facing override for `name`.
`name` stays the frozen identity and the daily schedule's input, so this lets
the name players see change without a membership change (see
server/data/README.md). Nullable with no default: existing rows keep showing
`name`, and the still-running previous deploy is unaffected (its queries name
their columns explicitly).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6ad5a5bd86bb'
down_revision: Union[str, Sequence[str], None] = 'e600e40823b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the nullable display_name column."""
    op.add_column(
        "characters",
        sa.Column("display_name", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    """Drop display_name; players see `name` again."""
    op.drop_column("characters", "display_name")

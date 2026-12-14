"""Suivi des entreprises ATS : nom affiché, sondages de découverte.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ats_company", sa.Column("company_name", sa.Text()))
    op.add_column(
        "ats_company", sa.Column("origin", sa.Text(), nullable=False, server_default="decouverte")
    )
    op.create_table(
        "ats_probe",
        sa.Column("company_normalized", sa.Text(), primary_key=True),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column(
            "probed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("found", sa.Boolean(), nullable=False),
    )
    op.execute("UPDATE source SET enabled = false WHERE id IN ('ats_welcomekit', 'france_travail')")


def downgrade() -> None:
    op.drop_table("ats_probe")
    op.drop_column("ats_company", "origin")
    op.drop_column("ats_company", "company_name")
    op.execute("UPDATE source SET enabled = true WHERE id IN ('ats_welcomekit', 'france_travail')")

"""resolve_3nf_issue_with_owner_data_duplication

Revision ID: 2a990da300c8
Revises: 0cd18df14bda
Create Date: 2026-12-18 00:35:08.720474

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2a990da300c8'
down_revision: Union[str, Sequence[str], None] = '0cd18df14bda'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    connection = op.get_bind()

    # Make sure every workspace has an OWNER in workspace_members,
    #    using workspaces.owner_id before that column is dropped.
    workspaces = connection.execute(
        sa.text("SELECT id, owner_id FROM workspaces")
    ).all()

    for workspace_id, owner_id in workspaces:
        has_owner = connection.execute(
            sa.text(
                "SELECT 1 FROM workspace_members "
                "WHERE workspace_id = :workspace_id AND role = 'OWNER'"
            ),
            {"workspace_id": workspace_id},
        ).first()

        if has_owner:
            continue

        is_member = connection.execute(
            sa.text(
                "SELECT 1 FROM workspace_members "
                "WHERE workspace_id = :workspace_id AND user_id = :user_id"
            ),
            {"workspace_id": workspace_id, "user_id": owner_id},
        ).first()

        if is_member:
            # Already in the workspace with another role: promote to OWNER.
            connection.execute(
                sa.text(
                    "UPDATE workspace_members SET role = 'OWNER' "
                    "WHERE workspace_id = :workspace_id AND user_id = :user_id"
                ),
                {"workspace_id": workspace_id, "user_id": owner_id},
            )
        else:
            # Not in the workspace at all: add as OWNER.
            connection.execute(
                sa.text(
                    "INSERT INTO workspace_members (user_id, workspace_id, role) "
                    "VALUES (:user_id, :workspace_id, 'OWNER')"
                ),
                {"workspace_id": workspace_id, "user_id": owner_id},
            )

    # Only one OWNER per workspace from now on.
    op.create_index('uq_workspace_owner', 'workspace_members', ['workspace_id'], unique=True, postgresql_where=sa.text("role = 'OWNER'"))

    # workspace_members is now the only place that stores the owner.
    op.drop_constraint(op.f('fk_workspaces_owner_id_users'), 'workspaces', type_='foreignkey')
    op.drop_column('workspaces', 'owner_id')


def downgrade() -> None:
    """Downgrade schema."""
    connection = op.get_bind()

    # Add the column as nullable: existing rows have no value yet.
    op.add_column('workspaces', sa.Column('owner_id', sa.BIGINT(), autoincrement=False, nullable=True))

    # Copy each OWNER from workspace_members into workspaces.owner_id.
    owners = connection.execute(
        sa.text(
            "SELECT workspace_id, user_id FROM workspace_members "
            "WHERE role = 'OWNER'"
        )
    ).all()

    for workspace_id, user_id in owners:
        connection.execute(
            sa.text(
                "UPDATE workspaces SET owner_id = :user_id "
                "WHERE id = :workspace_id"
            ),
            {"workspace_id": workspace_id, "user_id": user_id},
        )

    # Every workspace has an owner now, so the column can be NOT NULL.
    #    This fails if some workspace has no OWNER member.
    op.alter_column('workspaces', 'owner_id', nullable=False)
    op.create_foreign_key(op.f('fk_workspaces_owner_id_users'), 'workspaces', 'users', ['owner_id'], ['id'], ondelete='CASCADE')

    op.drop_index('uq_workspace_owner', table_name='workspace_members', postgresql_where=sa.text("role = 'OWNER'"))

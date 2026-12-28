"""una tarea se queda en su calendario cuando se borra la cuenta de quien la creó

Revision ID: a4d17e0c52b9
Revises: cc96fe6eec1e
Create Date: 2026-12-29 21:00:00

"""

import sqlalchemy as sa
from alembic import op

revision = "a4d17e0c52b9"
down_revision = "cc96fe6eec1e"
branch_labels = None
depends_on = None


def _clave():
    for clave in sa.inspect(op.get_bind()).get_foreign_keys("tarea"):
        if clave["constrained_columns"] == ["user_id"]:
            return clave["name"]


def _cambiar(nombre, ondelete, nullable):
    op.drop_constraint(_clave(), "tarea", type_="foreignkey")
    op.alter_column("tarea", "user_id", existing_type=sa.Integer(), nullable=nullable)
    op.create_foreign_key(
        nombre, "tarea", "user", ["user_id"], ["id"], ondelete=ondelete
    )


def upgrade():
    _cambiar("fk_tarea_user_id_user", "SET NULL", nullable=True)


def downgrade():
    # Las que se quedaron sin autor pasan a quien tiene el calendario.
    op.execute(
        "UPDATE tarea JOIN calendario ON calendario.id = tarea.calendario_id "
        "SET tarea.user_id = calendario.user_id WHERE tarea.user_id IS NULL"
    )
    _cambiar("tarea_ibfk_2", "CASCADE", nullable=False)

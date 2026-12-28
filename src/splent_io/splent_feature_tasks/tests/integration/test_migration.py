"""a4d17e0c52b9 con filas, sobre la tabla como la dejan las revisiones anteriores: subir,
bajar y volver a subir."""

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from splent_framework.db import db
from splent_framework.fixtures.fixtures import _reset_db

from splent_io.splent_feature_calendars.models import Calendario
from splent_io.splent_feature_tasks.tests.conftest import crear, tarea, usuario

VERSIONES = Path(__file__).resolve().parents[2] / "migrations" / "versions"


def _paso(nombre):
    spec = importlib.util.spec_from_file_location("tareas_sin_autor", VERSIONES / "a4d17e0c52b9_tareas_sin_autor.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    db.session.remove()
    with db.engine.connect() as conexion:
        with Operations.context(MigrationContext.configure(conexion)):
            getattr(modulo, nombre)()
        conexion.commit()


def _clave():
    [clave] = [k for k in sa.inspect(db.engine).get_foreign_keys("tarea") if k["constrained_columns"] == ["user_id"]]
    [columna] = [c for c in sa.inspect(db.engine).get_columns("tarea") if c["name"] == "user_id"]
    return clave["name"], clave["options"].get("ondelete"), columna["nullable"]


def _autores():
    with db.engine.begin() as conexion:
        return [fila[0] for fila in conexion.execute(sa.text("SELECT user_id FROM tarea ORDER BY id"))]


@pytest.fixture
def base(test_app):
    with test_app.app_context():
        _reset_db()
        yield
        _reset_db()


def test_bajar_y_subir_conserva_las_tareas(base):
    ana, luis = usuario("ana@example.com"), usuario("luis@example.com")
    personal = crear(Calendario(user_id=ana.id, nombre="Personal"))
    tarea(personal, "De Ana")
    apuntada = tarea(personal, "La apuntó Luis")
    apuntada.user_id = None
    db.session.commit()
    id_ana, id_luis = ana.id, luis.id

    _paso("downgrade")
    # La que no tenía autor pasa a quien tiene el calendario.
    assert _clave()[1:] == ("CASCADE", False)
    assert _autores() == [id_ana, id_ana]

    with db.engine.begin() as conexion:
        conexion.execute(sa.text("UPDATE tarea SET user_id = :luis WHERE titulo = 'La apuntó Luis'"), {"luis": id_luis})
    _paso("upgrade")
    assert _clave() == ("fk_tarea_user_id_user", "SET NULL", True)
    assert _autores() == [id_ana, id_luis]

    with db.engine.begin() as conexion:
        conexion.execute(sa.text("DELETE FROM user WHERE id = :luis"), {"luis": id_luis})
    assert _autores() == [id_ana, None]

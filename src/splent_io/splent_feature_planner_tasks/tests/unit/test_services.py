"""Tests unitarios de fechas y de cómo se agrupan las tareas (sin base de datos)."""

from datetime import date, datetime
from types import SimpleNamespace

from splent_io.splent_feature_planner_tasks.fechas import fecha_larga, nombre_dia
from splent_io.splent_feature_planner_tasks.models import Tarea
from splent_io.splent_feature_planner_tasks.vistas import agrupar_por_seccion, entradas_por_dia


def S(id, nombre, padre_id=None):
    return SimpleNamespace(id=id, nombre=nombre, padre_id=padre_id)


def T(id, *secciones):
    return SimpleNamespace(id=id, secciones=list(secciones))


def test_fechas_en_espanol():
    assert fecha_larga(datetime(2026, 10, 8, 7, 45)) == "jue 8 Oct 2026, 07:45"
    hoy = date(2026, 10, 7)
    assert [nombre_dia(date(2026, 10, d), hoy) for d in (7, 8, 6, 9)] == ["Hoy", "Mañana", "Ayer", "Viernes 9 de octubre"]
    assert nombre_dia(date(2027, 1, 1), hoy) == "Viernes 1 de enero de 2027"


def test_agrupar_por_seccion_con_subsecciones():
    uni, teoria, casa = S(1, "Uni"), S(2, "Teoría", 1), S(3, "Casa")
    general, tema, ambas, suelta = T(1, uni), T(2, teoria), T(3, uni, teoria), T(4)
    grupos = agrupar_por_seccion([general, tema, ambas, suelta], [uni, teoria, casa], "")
    assert [(g["seccion"] and g["seccion"].nombre, [t.id for t in g["tareas"]]) for g in grupos] == [
        ("Uni", [1]), (None, [4])]
    # la que está en la sección y en su subsección solo sale en la subsección
    assert [t.id for t in grupos[0]["subgrupos"][0]["tareas"]] == [2, 3]
    assert grupos[0]["total"] == 3
    # sin filtros salen también las vacías (para poder añadirles tareas)
    vacias = agrupar_por_seccion([], [uni, casa], "", mostrar_vacias=True)
    assert [g["seccion"] and g["seccion"].nombre for g in vacias] == ["Uni", "Casa", None]


def test_horario_y_entradas_del_calendario():
    charla = Tarea(titulo="Charla", fecha_limite=datetime(2026, 10, 10, 23, 59),
                   inicio=datetime(2026, 10, 7, 10, 0), fin=datetime(2026, 10, 7, 12, 0))
    assert charla.horario == "mié 7 Oct, 10:00–12:00"
    congreso = Tarea(titulo="Congreso", inicio=datetime(2026, 10, 7, 18, 0), fin=datetime(2026, 10, 9, 13, 0))
    dias = entradas_por_dia([charla, congreso], date(2026, 10, 1), date(2026, 10, 31))
    resumen = {d.day: [(e["tarea"].titulo, e["hora"], e["limite"]) for e in es] for d, es in dias.items()}
    assert resumen == {
        7: [("Charla", "10:00–12:00", False), ("Congreso", "18:00 →", False)],
        8: [("Congreso", "todo el día", False)],
        9: [("Congreso", "→ 13:00", False)],
        10: [("Charla", "23:59", True)],
    }

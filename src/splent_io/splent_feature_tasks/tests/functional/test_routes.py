"""Lista de tareas, pantalla de tarea y secciones por HTTP."""

import re
from datetime import datetime, timedelta

from splent_framework.helpers.test_helpers_auth import login
from splent_io.splent_feature_calendars.models import Calendario
from splent_io.splent_feature_tasks.fechas import ahora
from splent_io.splent_feature_tasks.models import Seccion, Tarea
from splent_io.splent_feature_tasks.tests.conftest import crear, seccion, tarea


def entrar(cliente, email="ana@example.com"):
    login(cliente, email, "test1234")


def cal(nombre):
    return Calendario.query.filter_by(nombre=nombre).first()


def test_requiere_sesion(cliente):
    assert cliente.get("/tareas/").status_code in (302, 401)


def test_lista_estilo_asana(cliente):
    with cliente.application.app_context():
        uni = seccion(cal("Personal"), "Uni")
        seccion(cal("Personal"), "Vacía", orden=2)
        tarea(cal("Personal"), "Examen", [uni])
        tarea(cal("De Luis"), "Secreta")
    entrar(cliente)
    r = cliente.get("/tareas/?cal=todos&vista=secciones")
    html = r.data.decode()
    assert r.status_code == 200 and "Examen" in html and "Secreta" not in html
    # «Nueva tarea» en el ⋯ de Personal, Uni y Vacía; en el de Personal se crean secciones. No hay «Sin sección»
    assert "menu-anadir" not in html and html.count('aria-label="Añadir tarea en') == 3
    assert "Sin sección" not in html
    assert 'aria-label="Nueva sección en Personal"' in html and "Añadir tarea…" not in html
    assert "Mis tareas" in html and 'data-plegar data-calendario' in html


def test_crear_tarea_con_seccion_y_volver(cliente):
    with cliente.application.app_context():
        uni_id, cal_id = seccion(cal("Personal"), "Uni").id, cal("Personal").id
    entrar(cliente)
    form = cliente.get(f"/tareas/nueva/?seccion={uni_id}").data.decode()
    assert f'value="{uni_id}"' in form and "checked" in form  # la sección ya marcada
    r = cliente.post(f"/tareas/nueva/?next=/tareas/%3Fvista%3Ddias", data={
        "titulo": "Entregar práctica", "calendario": cal_id, "fecha_limite": "2026-10-10T18:00",
        "secciones": [uni_id], "nueva_seccion": "Máster", "nueva_seccion_color": "#ff0000"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/tareas/?vista=dias")
    with cliente.application.app_context():
        t = Tarea.query.filter_by(titulo="Entregar práctica").first()
        assert sorted(s.nombre for s in t.secciones) == ["Máster", "Uni"]


def test_validaciones(cliente):
    with cliente.application.app_context():
        cal_id, ajeno = cal("Personal").id, cal("De Luis").id
        otra = Calendario(user_id=cal("Personal").user_id, nombre="Trabajo")
        from splent_framework.db import db
        db.session.add(otra); db.session.commit()
        sec_otra = seccion(otra, "Reuniones").id
    entrar(cliente)
    r = cliente.post("/tareas/nueva/", data={"titulo": "Mal", "calendario": cal_id,
                                             "inicio": "2026-10-07T12:00", "fin": "2026-10-07T10:00"})
    assert "Tiene que terminar después de empezar." in r.data.decode()
    r = cliente.post("/tareas/nueva/", data={"titulo": "Mal", "calendario": cal_id, "fin": "2026-10-07T10:00"})
    assert "Indica también cuándo empieza." in r.data.decode()
    r = cliente.post("/tareas/nueva/", data={"titulo": "Mal", "calendario": cal_id, "secciones": [sec_otra]})
    assert "Elige solo secciones del calendario «Personal»." in r.data.decode()
    assert cliente.post("/tareas/nueva/", data={"titulo": "Mal", "calendario": ajeno}).status_code == 200
    with cliente.application.app_context():
        assert Tarea.query.count() == 0


def test_editar_completar_borrar_y_permisos(cliente):
    with cliente.application.app_context():
        mia = tarea(cal("Personal"), "Mía").id
        ajena = tarea(cal("De Luis"), "Ajena").id
    entrar(cliente)
    assert cliente.get(f"/tareas/{mia}/editar/").status_code == 200
    for url in (f"/tareas/{ajena}/editar/", f"/tareas/{ajena}/borrar/"):
        assert cliente.get(url).status_code == 404
    assert cliente.post(f"/tareas/{ajena}/toggle/").status_code == 404
    r = cliente.post(f"/tareas/{mia}/toggle/", data={"next": "https://malo.example/"})
    assert r.headers["Location"].endswith("/tareas/")  # next externo ignorado
    with cliente.application.app_context():
        assert Tarea.query.get(mia).completada
    cliente.post(f"/tareas/{mia}/borrar/")
    with cliente.application.app_context():
        assert Tarea.query.get(mia) is None


def test_secciones_desde_la_lista(cliente):
    with cliente.application.app_context():
        cal_id, ajeno = cal("Personal").id, cal("De Luis").id
        de_luis = seccion(cal("De Luis"), "De Luis").id
    entrar(cliente)
    cliente.post("/secciones/nueva/", data={"calendario": cal_id, "nombre": "A", "color": "#00aa00"})
    cliente.post("/secciones/nueva/", data={"calendario": cal_id, "nombre": "B"})
    assert cliente.post("/secciones/nueva/", data={"calendario": ajeno, "nombre": "X"}).status_code == 404
    with cliente.application.app_context():
        a, b = (Seccion.query.filter_by(nombre=n).first().id for n in "AB")
    assert cliente.post("/secciones/ordenar/", data={"orden": [b, a]}).status_code == 204
    cliente.post(f"/secciones/{a}/actualizar/", data={"nombre": "Alfa", "color": "#123456"})
    with cliente.application.app_context():
        assert [s.nombre for s in Seccion.query.filter_by(calendario_id=cal_id).order_by(Seccion.orden)] == ["B", "Alfa"]
    for url, datos in ((f"/secciones/{de_luis}/actualizar/", {"nombre": "Hack"}),
                       (f"/secciones/{de_luis}/mover/", {"direccion": "arriba"}),
                       (f"/secciones/{de_luis}/borrar/", {})):
        assert cliente.post(url, data=datos).status_code == 404
    assert cliente.post("/secciones/ordenar/", data={"orden": ["abc"]}).status_code == 404


def test_vista_por_dias(cliente):
    base = ahora().replace(hour=12, minute=0, second=0, microsecond=0)
    with cliente.application.app_context():
        p = cal("Personal")
        tarea(p, "Tarde", fecha_limite=base + timedelta(hours=6))
        tarea(p, "Empieza hoy", fecha_limite=base + timedelta(days=5), inicio=base + timedelta(hours=1))
        tarea(p, "Sin fecha")
    entrar(cliente)
    html = cliente.get("/tareas/?vista=dias").data.decode()
    assert html.index("Hoy") < html.index("Empieza hoy") < html.index("Tarde") < html.index("Sin fecha")
    assert "Por día" in cliente.get("/tareas/").data.decode()  # la vista se recuerda


def test_arrastrar_tareas(cliente):
    from splent_io.splent_feature_tasks.tests.conftest import crear
    with cliente.application.app_context():
        personal = cal("Personal")
        uni, casa = seccion(personal, "Uni"), seccion(personal, "Casa", orden=2)
        teoria = seccion(personal, "Teoría", padre=uni)
        a, b = tarea(personal, "A", [uni]), tarea(personal, "B", [uni])
        tema = tarea(personal, "Tema", [uni, teoria])
        otro = crear(Calendario(user_id=personal.user_id, nombre="Trabajo"))
        ajena = seccion(otro, "Ajena")
        ids = {n: x.id for n, x in [("uni", uni), ("casa", casa), ("teoria", teoria), ("a", a), ("b", b), ("tema", tema), ("ajena", ajena)]}
    entrar(cliente)
    html = cliente.get("/tareas/?cal=todos").data.decode()
    assert f'data-id="{ids["a"]}"' in html and 'data-seccion=""' in html

    def mover(t, origen, destino, orden):
        return cliente.post("/tareas/mover/", data={"tarea": ids[t], "origen": origen, "destino": destino,
                                                    "orden": [ids[o] for o in orden]})
    # dentro de su sección: B pasa delante de A
    assert mover("b", ids["uni"], ids["uni"], ["b", "a"]).status_code == 204
    # A pasa de Uni a Casa
    mover("a", ids["uni"], ids["casa"], ["a"])
    # Tema sale de la subsección Teoría hacia Casa: deja también Uni
    mover("tema", ids["teoria"], ids["casa"], ["tema", "a"])
    # B sale de las secciones (arriba del calendario)
    mover("b", ids["uni"], "", ["b"])
    with cliente.application.app_context():
        t = {n: Tarea.query.get(ids[n]) for n in ("a", "b", "tema")}
        assert [s.nombre for s in t["a"].secciones] == ["Casa"] and t["b"].secciones == []
        assert t["tema"].orden < t["a"].orden and [s.nombre for s in t["tema"].secciones] == ["Casa"]
    # no se puede pasar a una sección de otro calendario
    assert mover("a", ids["casa"], ids["ajena"], ["a"]).status_code == 404


def _tres_calendarios(cliente):
    """Ana con Personal, Casa y Trabajo, una tarea en cada uno. Devuelve sus ids."""
    with cliente.application.app_context():
        ana = cal("Personal").usuario
        for nombre in ("Casa", "Trabajo"):
            crear(Calendario(user_id=ana.id, nombre=nombre))
        for nombre in ("Personal", "Casa", "Trabajo"):
            tarea(cal(nombre), f"Tarea de {nombre}")
        tarea(cal("De Luis"), "Tarea de Luis")
        return {n: cal(n).id for n in ("Personal", "Casa", "Trabajo", "De Luis")}


def test_elegir_varios_calendarios(cliente):
    ids = _tres_calendarios(cliente)
    entrar(cliente)
    html = cliente.get(f"/tareas/?cal={ids['Casa']},{ids['Trabajo']}&vista=secciones").data.decode()
    assert "Tarea de Casa" in html and "Tarea de Trabajo" in html
    assert "Tarea de Personal" not in html
    assert "<h1>Mis tareas</h1>" in html  # cada uno con su cabecera
    assert f'id="cal-{ids["Casa"]}"' in html and f'id="cal-{ids["Personal"]}"' not in html
    # cada pestaña marca o desmarca la suya, sin tocar las demás
    assert f'?cal={ids["Trabajo"]}" class="activo"' in html  # quitar Casa
    assert f'?cal={ids["Casa"]}" class="activo"' in html  # quitar Trabajo
    assert f'?cal={ids["Casa"]},{ids["Trabajo"]},{ids["Personal"]}"' in html  # añadir Personal
    # se recuerda en la sesión
    assert "Tarea de Personal" not in cliente.get("/tareas/").data.decode()


def test_quitar_el_ultimo_o_elegirlos_todos_es_ver_todos(cliente):
    ids = _tres_calendarios(cliente)
    entrar(cliente)
    html = cliente.get(f"/tareas/?cal={ids['Casa']}&vista=secciones").data.decode()
    assert '?cal=todos" class=""' in html  # «Todos» no está marcada
    assert '?cal=todos" class="activo" aria-current="true"\n     title="Quitar de la selección' in html  # desmarcar Casa
    assert "Tarea de Personal" not in html
    todos = ",".join(str(ids[n]) for n in ("Personal", "Casa", "Trabajo"))
    html = cliente.get(f"/tareas/?cal={todos}&vista=secciones").data.decode()
    assert '?cal=todos" class="activo" aria-current="true"' in html
    assert "Tarea de Personal" in html and "Tarea de Casa" in html and "Tarea de Trabajo" in html


def test_elegir_calendarios_ajenos_no_los_muestra(cliente):
    ids = _tres_calendarios(cliente)
    entrar(cliente)
    html = cliente.get(f"/tareas/?cal={ids['De Luis']},{ids['Casa']},x,,9999&vista=secciones").data.decode()
    assert "Tarea de Casa" in html and "Tarea de Luis" not in html
    html = cliente.get(f"/tareas/?cal={ids['De Luis']}&vista=secciones").data.decode()
    assert "Tarea de Luis" not in html  # como si no hubiera elegido ninguno
    assert "Tarea de Personal" in html


def test_elegidos_en_la_vista_por_dia_y_los_filtros(cliente):
    ids = _tres_calendarios(cliente)
    entrar(cliente)
    html = cliente.get(f"/tareas/?cal={ids['Casa']},{ids['Trabajo']}&vista=dias&q=tarea").data.decode()
    assert "Tarea de Casa" in html and "Tarea de Trabajo" in html and "Tarea de Personal" not in html
    assert "data-aqui" not in html  # «Ordenar calendarios» lleva antes a verlos todos


def _ruta(html):
    """Los textos de la ruta de migas de una página, en orden."""
    nav = html[html.index('<nav class="migas"'):]
    nav = nav[:nav.index("</nav>")]
    return " ".join(re.sub(r"<[^>]+>", " ", nav).split()).replace(" ,", ",")


def test_ruta_de_una_tarea_desde_la_lista(cliente):
    with cliente.application.app_context():
        c = cal("Personal")
        uni = seccion(c, "Uni")
        teoria = seccion(c, "Teoría", padre=uni)
        ocio = seccion(c, "Ocio", orden=2)
        suelta = tarea(c, "Suelta").id
        directa = tarea(c, "Directa", [uni]).id
        en_sub = tarea(c, "En sub", [uni, teoria]).id
        varias = tarea(c, "Varias", [teoria, ocio]).id
        cid, uid = c.id, uni.id
    entrar(cliente)
    assert _ruta(cliente.get(f"/tareas/{suelta}/editar/").data.decode()) == "Tareas › Personal › Suelta"
    html = cliente.get(f"/tareas/{directa}/editar/").data.decode()
    assert _ruta(html) == "Tareas › Personal › Uni › Directa"
    assert f'href="/tareas/?cal={cid}&amp;vista=secciones"' in html
    assert f'href="/tareas/?cal={cid}&amp;vista=secciones&amp;estado=todas&amp;seccion={uid}"' in html
    assert _ruta(cliente.get(f"/tareas/{en_sub}/editar/").data.decode()) == "Tareas › Personal › Uni › Teoría › En sub"
    assert _ruta(cliente.get(f"/tareas/{varias}/editar/").data.decode()) == "Tareas › Personal › Uni › Teoría, Ocio › Varias"
    assert _ruta(cliente.get("/tareas/nueva/").data.decode()) == "Tareas › Nueva tarea"


def test_ruta_vuelve_adonde_se_estaba_y_solo_dentro_del_sitio(cliente):
    with cliente.application.app_context():
        t = tarea(cal("Personal"), "Examen").id
    entrar(cliente)
    assert '<a href="/tareas/?cal=todos">Tareas</a>' in cliente.get(f"/tareas/{t}/editar/?next=/tareas/%3Fcal%3Dtodos").data.decode()
    assert '<a href="/tareas/">Tareas</a>' in cliente.get(f"/tareas/{t}/editar/?next=https://malo.example/").data.decode()


def test_ruta_de_una_tarea_desde_el_calendario(cliente):
    with cliente.application.app_context():
        c = cal("Personal")
        uni = seccion(c, "Uni")
        teoria = seccion(c, "Teoría", padre=uni)
        ocio = seccion(c, "Ocio", orden=2)
        momento = datetime(2026, 10, 22, 23, 59)
        suelta = tarea(c, "Suelta", fecha_limite=momento, inicio=datetime(2026, 10, 23, 9, 30)).id
        varias = tarea(c, "Varias", [teoria, ocio], fecha_limite=momento).id
        sin_fecha = tarea(c, "Sin fecha").id
        cid = c.id
    entrar(cliente)
    siguiente = "next=/calendario/2026/10/"
    # el día es el que se ha pulsado: esta tarea sale en dos
    html = cliente.get(f"/tareas/{suelta}/editar/?{siguiente}&dia=2026-10-22").data.decode()
    assert _ruta(html) == "Calendario › Jueves 22 de octubre › Personal › Suelta"
    assert '<a href="/calendario/2026/10/">Jueves 22 de octubre</a>' in html
    assert f'href="/calendario/?cal={cid}"' in html
    assert "Viernes 23 de octubre" in _ruta(cliente.get(f"/tareas/{suelta}/editar/?{siguiente}&dia=2026-10-23").data.decode())
    # sin indicarlo, o con un día que no vale, el suyo
    assert "Viernes 23 de octubre" in _ruta(cliente.get(f"/tareas/{suelta}/editar/?{siguiente}&dia=x").data.decode())
    assert _ruta(cliente.get(f"/tareas/{varias}/editar/?{siguiente}&dia=2026-10-22").data.decode()) == \
        "Calendario › Jueves 22 de octubre › Personal (Uni › Teoría, Ocio) › Varias"
    assert _ruta(cliente.get(f"/tareas/{sin_fecha}/editar/?{siguiente}").data.decode()) == "Calendario › Personal › Sin fecha"
    assert _ruta(cliente.get(f"/tareas/nueva/?{siguiente}&fecha=2026-10-22").data.decode()) == \
        "Calendario › Jueves 22 de octubre › Nueva tarea"

"""Plan de correcciones (dic. 2026), etapas 1 y 2: una prueba por cada «Listo cuando» del documento.

F1 lesiones · F2 peso inicial · F3 equipo completo (también en test_gyms.py) · F4 dónde entrena · F5 máquinas que
quedan fuera · F6 cardio · F7 repetición y duración · F8 textos · F9 diagnóstico de rechazos de la IA.
"""
import itertools

import pytest

from app.models import Ejercicio
from app.services import plan_reglas as reglas
from app.services import plan_service

TODOS_LOS_IMPLEMENTOS = ["mancuernas", "barra", "discos", "banco_plano", "banco_inclinable", "banco_predicador",
                         "banco_abdominal", "banco_romano", "rack", "barra_dominadas", "paralelas", "kettlebell"]
MAQUINAS = ["PRENSA_45", "EXT_CUADRICEPS", "CURL_FEMORAL_SENTADO", "JALON_DORSAL", "REMO_POLEA_BAJA", "POLEA_DOBLE",
            "PRESS_PECHO_MAQ", "PRESS_HOMBRO_MAQ", "GEMELOS_PARADO", "BICICLETA_ESTATICA", "REMO_ERGOMETRO",
            "CINTA_CORRER"]


@pytest.fixture()
def cuenta(client, con_consentimiento):
    """cuenta(**perfil) → encabezados de una cuenta con consentimiento y perfil completo."""

    def _crear(email="ana@pulsegym.app", **perfil) -> dict:
        h = con_consentimiento(email)
        datos = {"objetivo": "ganar_musculo", "nivel": "intermedio", "dias_por_semana": 3, "minutos_por_sesion": 60,
                 "edad": 30, "sexo": "masculino", "peso_kg": 80, **perfil}
        assert client.put("/api/perfil", json=datos, headers=h).status_code == 200
        return h

    return _crear


def nuevo_gym(client, h, nombre="Mutant", implementos=TODOS_LOS_IMPLEMENTOS, maquinas=MAQUINAS, mancuernas_max=None):
    gid = client.post("/api/gyms", json={"nombre": nombre}, headers=h).json()["id"]
    r = client.put(f"/api/gyms/{gid}/implementos",
                   json={"implementos": list(implementos), "mancuernas_max_kg": mancuernas_max}, headers=h)
    assert r.status_code == 200, r.text
    for codigo in maquinas:
        assert client.post(f"/api/gyms/{gid}/maquinas", json={"codigo": codigo}, headers=h).status_code == 201
    return gid


def generar(client, h, dias, lugar=None, esperado=201):
    cuerpo = {"dias": dias}
    if lugar is not None:
        cuerpo["lugar"] = lugar
    r = client.post("/api/plan", json=cuerpo, headers=h)
    assert r.status_code == esperado, r.text
    return r.json()


def en_gym(gid):
    return {"tipo": "gym", "gym_id": gid}


def codigos(plan) -> set[str]:
    return {e["ejercicio"]["codigo"] for d in plan["dias"] for e in d["ejercicios"]}


def lesion(client, h, zona, estado="activa", duele=False):
    r = client.post("/api/lesiones", json={"zona": zona, "tipo": "cronica", "estado": estado,
                                           "duele_con_carga": duele}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


SEMANAS = [["lunes", "miercoles", "viernes"], ["lunes", "martes", "jueves", "viernes"],
           ["lunes", "martes", "miercoles", "viernes", "sabado"]]


# ---------------- F1: lesiones ----------------
def test_con_hombro_y_espalda_baja_activos_no_hay_flexiones_ni_zancadas_con_peso(client, cuenta):
    h = cuenta()
    gid = nuevo_gym(client, h)
    lesion(client, h, "hombro")
    lesion(client, h, "espalda_baja")
    prohibidos = {"FLEXIONES", "FLEXIONES_RODILLAS", "FLEXIONES_INCLINADAS", "FLEXIONES_DIAMANTE", "FACE_PULL",
                  "ZANCADAS_MANCUERNAS", "SENTADILLA_BULGARA", "SENTADILLA_GOBLET"}
    for dias in SEMANAS:
        plan = generar(client, h, dias, en_gym(gid))["plan"]
        assert not codigos(plan) & prohibidos, dias


def test_si_duele_con_carga_en_recuperacion_solo_quedan_los_de_peso_corporal(client, cuenta, db):
    h = cuenta()
    gid = nuevo_gym(client, h)
    lid = lesion(client, h, "rodilla", estado="reintroduccion", duele=True)
    plan = generar(client, h, SEMANAS[1], en_gym(gid))["plan"]
    for codigo in codigos(plan):
        e = db.query(Ejercicio).filter_by(codigo=codigo).one()
        if any(c.zona.codigo == "rodilla" for c in e.contraindicaciones):
            assert e.categoria_equipo == "sin_equipo", codigo
    # Si deja de doler con carga, el plan se vuelve a armar solo (PG-20) y vuelven los de rodilla con peso.
    version = plan["version"]
    client.patch(f"/api/lesiones/{lid}", json={"duele_con_carga": False}, headers=h)
    nuevo = client.get("/api/plan", headers=h).json()["plan"]
    assert nuevo["version"] == version + 1 and nuevo["motivo"] == "lesion"


# ---------------- F2: peso inicial ----------------
def test_en_un_gym_con_mancuernas_hasta_8_kg_nunca_se_sugiere_mas(client, cuenta):
    h = cuenta(nivel="avanzado", peso_kg=107, altura_cm=181)
    gid = nuevo_gym(client, h, implementos=["mancuernas", "banco_plano", "banco_inclinable"], maquinas=[],
                    mancuernas_max=8)
    plan = generar(client, h, SEMANAS[1], en_gym(gid))["plan"]
    pesos = [e["peso_sugerido"] for d in plan["dias"] for e in d["ejercicios"] if e["peso_sugerido"]]
    con_mancuernas = [p for p in pesos if p["unidad"] == "por_mancuerna"]
    assert con_mancuernas and all(p["peso_kg"] <= 8 for p in con_mancuernas)
    assert all("por mancuerna" in p["texto"] for p in con_mancuernas)


# ---------------- F3: equipo completo ----------------
def test_mutant_sin_predicador_nunca_recibe_el_curl_en_predicador(client, cuenta):
    h = cuenta()
    gid = nuevo_gym(client, h, implementos=["mancuernas", "barra", "banco_plano"], maquinas=["POLEA_DOBLE"])
    for dias in SEMANAS:
        assert "CURL_PREDICADOR" not in codigos(generar(client, h, dias, en_gym(gid))["plan"])


# ---------------- F4: dónde entrena ----------------
def test_en_casa_solo_ejercicios_sin_equipo(client, cuenta):
    h = cuenta()
    nuevo_gym(client, h)  # aunque tenga un gym, eligió entrenar en casa
    plan = generar(client, h, SEMANAS[0], {"tipo": "casa"})["plan"]
    assert {e["ejercicio"]["categoria_equipo"] for d in plan["dias"] for e in d["ejercicios"]} == {"sin_equipo"}
    assert plan["lugar"] == {"tipo": "casa", "gym_id": None, "nombre": "En casa, sin equipo"}
    assert plan["maquinas_fuera"] == []


def test_un_principiante_en_un_gym_con_equipo_usa_maquinas_y_pesas(client, cuenta, db):
    """Decisión del 17/12/2026: antes recibía solo ejercicios con su cuerpo porque la dificultad iba primero."""
    h = cuenta(nivel="principiante")
    gid = nuevo_gym(client, h)
    plan = generar(client, h, SEMANAS[0], en_gym(gid))["plan"]
    ejercicios = [e["ejercicio"] for d in plan["dias"] for e in d["ejercicios"]]
    con_equipo = [e for e in ejercicios if e["categoria_equipo"] != "sin_equipo"]
    assert len(con_equipo) >= len(ejercicios) * 0.75, [e["codigo"] for e in ejercicios]
    # Lo difícil sigue fuera para un principiante, aunque tenga el equipo.
    dificiles = {c for c, in db.query(Ejercicio.codigo).filter(Ejercicio.dificultad == "dificil")}
    assert not {e["codigo"] for e in ejercicios} & dificiles


def test_el_plan_de_un_gym_solo_usa_su_equipo_y_recuerda_el_lugar(client, cuenta, db):
    h = cuenta()
    gid = nuevo_gym(client, h, implementos=["mancuernas"], maquinas=["PRESS_PECHO_MAQ"])
    nuevo_gym(client, h, nombre="Otro gym")  # con todo: no debe usarse
    plan = generar(client, h, SEMANAS[0], en_gym(gid))["plan"]
    assert plan["lugar"]["gym_id"] == gid and plan["lugar"]["nombre"] == "Mutant"
    for d in plan["dias"]:
        for e in d["ejercicios"]:
            assert set(e["ejercicio"]["maquinas"]) <= {"Mancuernas", "Press de pecho en máquina"}, e["ejercicio"]
    # Una regeneración automática (lesión nueva) conserva el lugar.
    lesion(client, h, "rodilla")
    nuevo = client.get("/api/plan", headers=h).json()["plan"]
    assert nuevo["motivo"] == "lesion" and nuevo["lugar"]["gym_id"] == gid


def test_el_lugar_se_valida(client, cuenta, registrar):
    h = cuenta()
    ajeno = nuevo_gym(client, registrar("otro@pulsegym.app"), maquinas=[])
    generar(client, h, SEMANAS[0], {"tipo": "gym"}, esperado=422)
    generar(client, h, SEMANAS[0], en_gym(ajeno), esperado=404)  # el gym de otra persona "no existe"
    generar(client, h, SEMANAS[0], {"tipo": "playa"}, esperado=422)


# ---------------- F5: máquinas que quedan fuera ----------------
def test_cada_maquina_sin_usar_tiene_su_motivo(client, cuenta):
    h = cuenta()
    gid = nuevo_gym(client, h)
    lesion(client, h, "espalda_baja")
    plan = generar(client, h, SEMANAS[0], en_gym(gid))["plan"]
    fuera = {m["nombre"]: m["motivo"] for m in plan["maquinas_fuera"]}
    assert all(fuera.values())
    # La prensa 45° carga la espalda baja: queda fuera y se dice por qué.
    assert "Prensa de piernas 45°" in fuera and "espalda baja" in fuera["Prensa de piernas 45°"]
    usadas = {m for d in plan["dias"] for e in d["ejercicios"] for m in e["ejercicio"]["maquinas"]}
    usadas |= {"Bicicleta estática", "Cinta de correr", "Remo ergómetro"} if plan["cardio"] else set()
    detalle = client.get(f"/api/gyms/{gid}", headers=h).json()
    for gm in detalle["inventario"]:
        nombre = gm["maquina"]["nombre"]
        assert nombre in usadas or nombre in fuera, nombre


# ---------------- F6: cardio ----------------
def test_bajar_grasa_trae_cardio_permitido_para_tus_lesiones(client, cuenta):
    h = cuenta(objetivo="bajar_grasa")
    gid = nuevo_gym(client, h)
    lesion(client, h, "espalda_baja")
    plan = generar(client, h, SEMANAS[0], en_gym(gid))["plan"]
    cardio = plan["cardio"]
    assert cardio and cardio["minutos"] > 0 and cardio["texto"]
    opciones = [o["codigo"] for o in cardio["opciones"]]
    assert "REMO_ERGOMETRO" not in opciones and opciones[0] == "BICICLETA_ESTATICA"  # bici en vez de remo
    # La duración de cada día incluye el cardio.
    sin_cardio = generar(client, cuenta("b@pulsegym.app"), SEMANAS[0], {"tipo": "casa"})["plan"]
    assert sin_cardio["cardio"] is None  # ganar músculo: sin bloque de cardio


def test_hoy_ofrece_el_cardio_que_hay_en_el_gym_del_dia(client, cuenta):
    h = cuenta(objetivo="bajar_grasa")
    gid = nuevo_gym(client, h)
    plan = generar(client, h, SEMANAS[0], en_gym(gid))["plan"]
    dia = plan["dias"][0]["dia"]
    sesion = client.get(f"/api/hoy?gym_id={gid}&dia={dia}", headers=h).json()["sesion"]
    assert sesion["cardio"]["opciones"][0]["codigo"] == "BICICLETA_ESTATICA"
    assert sesion["minutos_estimados"] >= sesion["cardio"]["minutos"]
    # En un gym sin máquinas de cardio, queda el cardio sin equipo.
    otro = nuevo_gym(client, h, nombre="Sin cardio", maquinas=[])
    sesion = client.get(f"/api/hoy?gym_id={otro}&dia={dia}", headers=h).json()["sesion"]
    assert {o["codigo"] for o in sesion["cardio"]["opciones"]} <= {"CAMINATA_RAPIDA", "TROTE_EN_EL_LUGAR",
                                                                    "SALTOS_TIJERA", "BURPEES"}


def test_ganar_musculo_no_lleva_cardio_y_el_cardio_sale_del_tiempo_de_la_sesion():
    ctx = ctx_real(objetivo="bajar_grasa", minutos=60)
    assert ctx.cardio_minutos == reglas.CARDIO_MINUTOS["bajar_grasa"]
    assert ctx.n_ejercicios == reglas.ejercicios_por_minutos("musculo", "intermedio", 60 - ctx.cardio_minutos)
    assert ctx_real(objetivo="ganar_musculo").cardio_minutos == 0


# ---------------- F7: repetición y duración ----------------
def test_nunca_mas_de_2_variantes_del_mismo_movimiento_por_dia(client, cuenta):
    h = cuenta(minutos_por_sesion=120)
    gid = nuevo_gym(client, h)
    lesion(client, h, "hombro")  # pocas opciones de espalda: antes salían 4 curls el día de tirón
    for dias in SEMANAS + [list(reglas.DIAS_SEMANA[:6])]:
        plan = generar(client, h, dias, en_gym(gid))["plan"]
        for d in plan["dias"]:
            movimientos = [e["ejercicio"]["codigo"].split("_")[0] + e["ejercicio"]["musculo_principal"]
                           for e in d["ejercicios"]]
            assert max(movimientos.count(m) for m in movimientos) <= 2, (dias, d["dia"], movimientos)


def test_dos_dias_no_comparten_mas_de_la_mitad_salvo_que_lo_diga(client, cuenta):
    h = cuenta(minutos_por_sesion=90)
    gid = nuevo_gym(client, h)
    for dias in SEMANAS + [list(reglas.DIAS_SEMANA[:6])]:
        plan = generar(client, h, dias, en_gym(gid))["plan"]
        for a, b in itertools.combinations(plan["dias"], 2):
            comunes = {e["ejercicio"]["codigo"] for e in a["ejercicios"]} & {e["ejercicio"]["codigo"] for e in b["ejercicios"]}
            if len(comunes) > min(len(a["ejercicios"]), len(b["ejercicios"])) // 2:
                assert any("comparten" in x and a["dia_nombre"].lower() in x for x in plan["avisos"]), (dias, a["dia"], b["dia"])


def test_si_la_sesion_dura_mucho_menos_que_tus_minutos_se_avisa_cuanto_dura(client, cuenta):
    h = cuenta(minutos_por_sesion=120)
    plan = generar(client, h, SEMANAS[0], en_gym(nuevo_gym(client, h)))["plan"]
    assert any("Tus sesiones duran unos" in a and "de los 120" in a for a in plan["avisos"])


def test_variar_semana_cambia_repetidos_por_otros_del_mismo_musculo():
    ctx = ctx_ficticio(["lunes", "miercoles", "viernes"], n=6)
    plan = reglas.PlanPropuesto("", [
        reglas.DiaPlan(d, "", ["pecho"], "", [reglas.EjercicioPlan(f"PECHO_{i}", 3, 8, 12, 60) for i in range(2)])
        for d in ("lunes", "miercoles")
    ])
    avisos = reglas.variar_semana(plan, ctx)
    lunes, miercoles = ({e.codigo for e in d.ejercicios} for d in plan.dias)
    assert len(lunes & miercoles) <= 1 and not avisos
    assert all(c.startswith("PECHO_") for c in miercoles)


# ---------------- F8: textos ----------------
def test_el_titulo_del_dia_nombra_solo_los_musculos_que_trabaja():
    ctx = ctx_ficticio(["lunes", "martes", "miercoles"], sin=("espalda",))  # días seguidos → empuje, tirón, pierna
    ctx.grupos_omitidos["espalda"] = "tus lesiones impiden por ahora todos los ejercicios de este grupo."
    revision = reglas.validar(reglas.armar_con_reglas(ctx), ctx)
    assert revision.ok, revision.errores
    plan = revision.plan
    tiron = next(d for d in plan.dias if d.enfoque.startswith("Tirón"))
    assert "espalda" not in tiron.enfoque.lower() and tiron.enfoque == "Tirón: bíceps y abdomen"
    # La descripción no repite la lista de músculos dos veces.
    assert tiron.explicacion == "Día de tirón: trabajas bíceps y abdomen."


def test_una_explicacion_de_la_ia_que_nombra_un_musculo_ajeno_se_reemplaza():
    ctx = ctx_ficticio(["lunes", "martes", "miercoles"])
    dia_pierna = next(d for d in ctx.dias if ctx.plantilla_por_dia[d] == "pierna")
    d = reglas.DiaPlan(dia_pierna, "", [], "Hoy trabajas pecho y piernas.",
                       [reglas.EjercicioPlan(f"{g.upper()}_0", 3, 8, 12, 60)
                        for g in ("cuadriceps", "isquiotibiales", "gluteos", "pantorrillas")])
    errores, correcciones = [], []
    reglas.revisar_dia(d, ctx, errores, correcciones)
    assert not errores and "pecho" not in d.explicacion.lower() and d.explicacion.startswith("Día de pierna")
    # Nombrar la zona de una lesión ("espalda baja") no cuenta como nombrar el músculo espalda.
    assert reglas.grupos_ajenos(ctx, "Cuidamos tu espalda baja y tu hombro.", ["cuadriceps"]) == []


# ---------------- F9: diagnóstico de la IA ----------------
def test_los_rechazos_de_la_ia_se_guardan_por_categoria_sin_texto_externo():
    errores = ["XYZ (Lunes): está contraindicado por la lesión de rodilla",
               "el Lunes tiene 2 ejercicios válidos y necesita al menos 4", "texto raro de la IA"]
    assert plan_service.categoria_rechazo(errores) == "RESPUESTA_INVALIDA[CONTRAINDICADO,POCOS_EJERCICIOS]"
    assert plan_service.categoria_rechazo(["algo desconocido"]) == "RESPUESTA_INVALIDA[OTRO]"


# ---------------- Ayudas sin base de datos ----------------
NOMBRES = {"pecho": "Pecho", "espalda": "Espalda", "hombros": "Hombros", "biceps": "Bíceps", "triceps": "Tríceps",
           "cuadriceps": "Cuádriceps", "isquiotibiales": "Isquiotibiales", "gluteos": "Glúteos y cadera",
           "pantorrillas": "Pantorrillas", "core": "Core y abdomen", "cardio": "Cardio"}


def ctx_ficticio(dias, n=3, sin=(), **kw) -> reglas.Contexto:
    """n ejercicios por grupo con movimientos distintos (PECHO_0, PECHO_1…), sin lesiones."""
    permitidos = {}
    for g in NOMBRES:
        if g in sin or g == "cardio":
            continue
        for i in range(n):
            c = f"{g.upper()}_{i}"
            permitidos[c] = reglas.EjercicioInfo(i, c, c.title(), g, i == 0, "media", "maquina")
    base = dict(dias=dias, objetivo="ganar_musculo", objetivo_tipo="musculo", nivel="intermedio", minutos=60,
                permitidos=permitidos, bloqueados={}, nombres_grupos=NOMBRES, zonas={},
                nombres_zonas={"espalda_baja": "Espalda baja", "hombro": "Hombro"})
    return reglas.preparar(reglas.Contexto(**{**base, **kw}))


def ctx_real(objetivo="ganar_musculo", minutos=60) -> reglas.Contexto:
    ctx = ctx_ficticio(["lunes", "jueves"], objetivo=objetivo, objetivo_tipo=reglas.OBJETIVO_A_TIPO[objetivo],
                       minutos=minutos)
    ctx.permitidos["BICICLETA_ESTATICA"] = reglas.EjercicioInfo(99, "BICICLETA_ESTATICA", "Bici", "cardio", False,
                                                                "facil", "maquina")
    return reglas.preparar(ctx)

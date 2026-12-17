"""N4 (dieta sugerida) y N5 (horario del día)."""
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Dieta, LlamadaIA, PreferenciasDieta
from app.services import dieta_alimentos as ali
from app.services import dieta_ia
from app.services import dieta_reglas as reglas
from app.services.ia_cliente import ErrorIA

PERFIL = {"objetivo": "bajar_grasa", "nivel": "principiante", "dias_por_semana": 3, "minutos_por_sesion": 60,
          "edad": 30, "sexo": "masculino", "peso_kg": 107, "altura_cm": 181}
PREFS = {"alergias": ["mani"], "no_come": ["cerdo"], "comidas_por_dia": 4, "presupuesto": "medio"}


@pytest.fixture()
def cuenta(client, con_consentimiento):
    def _crear(email="ana@pulsegym.app", prefs=PREFS, **perfil) -> dict:
        h = con_consentimiento(email)
        assert client.put("/api/perfil", json={**PERFIL, **perfil}, headers=h).status_code == 200
        if prefs is not None:
            r = client.put("/api/dieta/preferencias", json=prefs, headers=h)
            assert r.status_code == 200, r.text
        return h

    return _crear


@pytest.fixture()
def ia_dieta(monkeypatch):
    """ia_dieta(f) → la IA de la dieta responde con f(ctx, base, errores, limite). f puede lanzar ErrorIA."""

    def _fijar(funcion):
        monkeypatch.setitem(dieta_ia.PROVEEDORES, "simulada", funcion)

    return _fijar


def ctx_de(alergias=frozenset(), no_come=frozenset(), presupuesto="medio", comidas=4, objetivo="bajar_grasa"):
    m = reglas.metas(80, 175, 35, "femenino", None, objetivo, "intermedio", 60)
    return reglas.Contexto(m, list(reglas.MOMENTOS_POR_COMIDAS[comidas]), reglas.permitidos(set(alergias), set(no_come), presupuesto),
                           set(alergias), set(no_come), objetivo, 80)


def codigos(propuesta: reglas.Propuesta) -> set[str]:
    return {i.codigo for comidas in propuesta.dias.values() for c in comidas for i in c.items}


# ---------------- N5: horario ----------------
def test_el_horario_empieza_vacio_con_los_siete_dias(client, registrar):
    h = registrar()
    dias = client.get("/api/horario", headers=h).json()["dias"]
    assert list(dias) == ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
    assert all(v == [] for v in dias.values())


def test_guardar_un_dia_lo_ordena_por_hora_y_lo_copia_a_otros_dias(client, registrar):
    h = registrar()
    items = [
        {"hora": "18:30", "tipo": "gym"},
        {"hora": "07:30", "tipo": "comida", "comida": "desayuno"},
        {"hora": "06:00", "tipo": "cardio", "titulo": "Trote", "minutos": 20},
    ]
    r = client.put("/api/horario/lunes", json={"items": items, "copiar_a": ["miercoles"]}, headers=h)
    assert r.status_code == 200, r.text
    dias = r.json()["dias"]
    assert [i["hora"] for i in dias["lunes"]] == ["06:00", "07:30", "18:30"]
    assert [i["hora"] for i in dias["miercoles"]] == ["06:00", "07:30", "18:30"]
    assert dias["martes"] == []
    # Guardar de nuevo reemplaza (no acumula)
    r = client.put("/api/horario/lunes", json={"items": [{"hora": "19:00", "tipo": "gym"}]}, headers=h)
    assert [i["hora"] for i in r.json()["dias"]["lunes"]] == ["19:00"]
    assert len(r.json()["dias"]["miercoles"]) == 3


@pytest.mark.parametrize("item", [
    {"hora": "25:00", "tipo": "gym"},
    {"hora": "7:30", "tipo": "gym"},
    {"hora": "07:30", "tipo": "comida"},  # falta qué comida
    {"hora": "07:30", "tipo": "otro"},  # falta el título
    {"hora": "07:30", "tipo": "cardio", "minutos": 500},
])
def test_el_horario_rechaza_datos_invalidos(client, registrar, item):
    h = registrar()
    assert client.put("/api/horario/lunes", json={"items": [item]}, headers=h).status_code == 422


def test_una_sola_hora_de_gym_por_dia(client, registrar):
    h = registrar()
    items = [{"hora": "07:00", "tipo": "gym"}, {"hora": "18:00", "tipo": "gym"}]
    assert client.put("/api/horario/lunes", json={"items": items}, headers=h).status_code == 422


def test_cada_persona_ve_solo_su_horario(client, registrar):
    ana, luis = registrar("ana@pulsegym.app"), registrar("luis@pulsegym.app")
    client.put("/api/horario/lunes", json={"items": [{"hora": "18:00", "tipo": "gym"}]}, headers=ana)
    assert client.get("/api/horario", headers=luis).json()["dias"]["lunes"] == []


# ---------------- N4: reglas de la dieta ----------------
def test_bajar_grasa_nunca_baja_del_gasto_en_reposo_ni_del_minimo():
    m = reglas.metas(50, 155, 30, "femenino", None, "bajar_grasa", "principiante", 30)
    reposo = reglas.gasto_reposo(50, 155, 30, "femenino")
    assert m.kcal_descanso >= min(reposo, reglas.MINIMO_KCAL["femenino"]) - 25
    assert m.kcal_descanso >= reglas.MINIMO_KCAL["femenino"] - 25


def test_el_dia_de_entreno_tiene_mas_calorias_que_el_de_descanso():
    m = reglas.metas(70, 175, 30, "masculino", None, "salud_general", "intermedio", 60)
    assert m.kcal_entreno > m.kcal_descanso


def test_la_proteina_usa_el_peso_de_referencia_y_no_el_total():
    con_sobrepeso = reglas.metas(130, 175, 30, "masculino", None, "bajar_grasa", "principiante", 60)
    assert con_sobrepeso.proteina_g <= 1.8 * 25 * 1.75 ** 2 + 5  # IMC 25 a 1,75 m


@pytest.mark.parametrize("alergeno", sorted(ali.ALERGENOS))
def test_nunca_sugiere_un_alimento_con_su_alergia(alergeno):
    ctx = ctx_de(alergias={alergeno})
    p = reglas.armar(ctx)
    assert not any(alergeno in ali.POR_CODIGO[c].alergenos for c in codigos(p))
    assert reglas.revisar(p, ctx) == []


@pytest.mark.parametrize("tipo", sorted(ali.NO_COME))
def test_nunca_sugiere_lo_que_no_come(tipo):
    ctx = ctx_de(no_come={tipo})
    p = reglas.armar(ctx)
    assert not any(ali.POR_CODIGO[c].tipo == tipo for c in codigos(p))


def test_el_presupuesto_bajo_solo_usa_alimentos_baratos():
    p = reglas.armar(ctx_de(presupuesto="bajo"))
    assert all(ali.POR_CODIGO[c].costo == 1 for c in codigos(p))


@pytest.mark.parametrize("comidas", [3, 4, 5])
def test_las_comidas_del_dia_y_las_calorias_cumplen_las_metas(comidas):
    ctx = ctx_de(comidas=comidas)
    p = reglas.armar(ctx)
    for tipo, cs in p.dias.items():
        assert [c.momento for c in cs] == reglas.MOMENTOS_POR_COMIDAS[comidas]
        kcal, _ = reglas.totales(cs)
        assert abs(kcal - ctx.metas.kcal(tipo)) <= ctx.metas.kcal(tipo) * reglas.TOLERANCIA_KCAL


def test_entreno_y_descanso_no_son_el_mismo_menu():
    p = reglas.armar(ctx_de())
    assert [c.plato for c in p.dias["entreno"]] != [c.plato for c in p.dias["descanso"]]


def test_la_revision_rechaza_alergenos_nombres_de_plato_y_calorias_fuera_de_rango():
    ctx = ctx_de(alergias={"mani"})
    p = reglas.armar(ctx)
    p.dias["entreno"][0].items.append(reglas.Item("MANI", 1))
    p.dias["descanso"][0].plato = "Pan con maní"
    p.dias["descanso"][1].items[0].porciones = 3  # muchas palmas: se pasa de calorías
    errores = " | ".join(reglas.revisar(p, ctx))
    assert "MANI: no lo puede comer" in errores
    assert "menciona un alimento que no puede comer (mani)" in errores
    assert "kcal y debe estar cerca" in errores


def test_las_porciones_de_la_ia_se_llevan_al_paso_y_al_maximo():
    comidas = [reglas.Comida("desayuno", "x", [reglas.Item("HUEVO", 1.4), reglas.Item("ARROZ", 9)])]
    assert len(reglas.corregir_porciones(comidas)) == 2
    assert [i.porciones for i in comidas[0].items] == [1, 3]


def test_textos_de_porciones_caseras():
    assert ali.texto_porcion(ali.POR_CODIGO["POLLO"], 1.5) == "1½ palmas de pollo"
    assert ali.texto_porcion(ali.POR_CODIGO["ARROZ"], 0.5) == "½ puño de arroz"
    assert ali.texto_porcion(ali.POR_CODIGO["HUEVO"], 2) == "2 huevos"


# ---------------- N4: API ----------------
def test_las_preferencias_de_dieta_exigen_consentimiento(client, registrar):
    h = registrar()
    r = client.put("/api/dieta/preferencias", json=PREFS, headers=h)
    assert r.status_code == 403 and r.json()["codigo"] == "consentimiento_requerido"
    assert client.get("/api/dieta", headers=h).json()["puede_generar"] is False


def test_sin_preferencias_se_explica_que_falta(client, cuenta):
    h = cuenta(prefs=None)
    estado = client.get("/api/dieta", headers=h).json()
    assert not estado["puede_generar"] and "alergias" in estado["motivo"]
    assert {o["codigo"] for o in estado["alergenos"]} == set(ali.ALERGENOS)


def test_no_hay_dieta_para_menores_de_edad(client, cuenta):
    h = cuenta(edad=17)
    assert "menores de 18" in client.get("/api/dieta", headers=h).json()["motivo"]
    r = client.post("/api/dieta/generar", headers=h)
    assert r.status_code == 400 and r.json()["codigo"] == "dieta_no_disponible"


def test_con_una_condicion_medica_se_deriva_a_un_profesional(client, cuenta):
    h = cuenta(prefs={**PREFS, "condicion_medica": True})
    r = client.post("/api/dieta/generar", headers=h)
    assert r.status_code == 400 and "profesional" in r.json()["detail"]


def test_generar_la_dieta_con_la_ia(client, cuenta):
    h = cuenta()
    r = client.post("/api/dieta/generar", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()["dieta"]
    assert d["origen"] == "ia" and d["version"] == 1 and not d["desactualizada"]
    assert [x["tipo"] for x in d["dias"]] == ["entreno", "descanso"]
    assert [c["momento"] for c in d["dias"][0]["comidas"]] == reglas.MOMENTOS_POR_COMIDAS[4]
    textos = " ".join(i["texto"] for dia in d["dias"] for c in dia["comidas"] for i in c["items"])
    assert "maní" not in textos and "cerdo" not in textos
    assert d["calorias_entreno"] > d["calorias_descanso"]


def test_si_cambia_el_peso_la_dieta_queda_desactualizada_y_otra_version_archiva_la_anterior(client, cuenta, db):
    h = cuenta()
    client.post("/api/dieta/generar", headers=h)
    client.put("/api/perfil", json={"peso_kg": 100}, headers=h)
    assert client.get("/api/dieta", headers=h).json()["dieta"]["desactualizada"]
    d = client.post("/api/dieta/generar", headers=h).json()["dieta"]
    assert d["version"] == 2 and not d["desactualizada"]
    assert [x.estado for x in db.scalars(select(Dieta).order_by(Dieta.version))] == ["archivada", "activa"]


def test_si_la_ia_propone_un_alergeno_se_rechaza_y_se_reintenta(client, cuenta, db, ia_dieta):
    llamadas = []

    def con_mani(ctx, base, errores, limite):
        llamadas.append(list(errores))
        datos = dieta_ia.a_json(base)
        if len(llamadas) == 1:
            datos["entreno"][0]["items"].append({"codigo": "MANI", "porciones": 1})
        return "simulada", datos

    ia_dieta(con_mani)
    h = cuenta()
    d = client.post("/api/dieta/generar", headers=h).json()["dieta"]
    assert d["origen"] == "ia"
    assert any("MANI: no lo puede comer" in e for e in llamadas[1])
    detalles = [x.detalle for x in db.scalars(select(LlamadaIA).where(LlamadaIA.tipo == "dieta").order_by(LlamadaIA.id))]
    assert detalles[0] == "RESPUESTA_INVALIDA[NO_PUEDE_COMER]"


def test_si_la_ia_falla_queda_la_dieta_de_reglas(client, cuenta, db, ia_dieta):
    def falla(*_):
        raise ErrorIA("sin conexión", categoria="CONEXION")

    ia_dieta(falla)
    h = cuenta()
    d = client.post("/api/dieta/generar", headers=h).json()["dieta"]
    assert d["origen"] == "reglas" and d["dias"][0]["comidas"]
    assert db.scalar(select(LlamadaIA.detalle).where(LlamadaIA.tipo == "dieta")) == "CONEXION"


def test_sin_cupo_de_ia_la_dieta_sale_de_reglas(client, cuenta, monkeypatch):
    monkeypatch.setattr(get_settings(), "ia_limite_dietas_dia", 0)
    h = cuenta()
    assert client.post("/api/dieta/generar", headers=h).json()["dieta"]["origen"] == "reglas"


def test_retirar_el_consentimiento_borra_preferencias_y_dietas(client, cuenta, db):
    h = cuenta()
    client.post("/api/dieta/generar", headers=h)
    assert client.put("/api/consentimiento", json={"acepta": False}, headers=h).status_code == 200
    assert db.scalar(select(PreferenciasDieta)) is None and db.scalar(select(Dieta)) is None


def test_lo_que_se_envia_a_la_ia_no_incluye_alergias_ni_peso():
    ctx = ctx_de(alergias={"mani"}, no_come={"cerdo"})
    texto = dieta_ia.prompt(ctx, reglas.armar(ctx), []).lower()
    assert "maní" not in texto and "cerdo" not in texto and "80 kg" not in texto

"""N4: dieta sugerida. Coordina preferencias, metas, la IA y el guardado de cada versión.

Flujo de `generar` (hace commit):
1. Comprueba que se pueda: consentimiento, mayor de edad, sin condición médica que requiera un profesional y con
   edad, altura, peso y objetivo.
2. Las reglas fijan las metas y arman una dieta válida (también es el respaldo).
3. La IA propone los platos dentro de la lista permitida; se valida y, si falla, se le pide de nuevo una vez.
   Cada llamada queda registrada en llamada_ia (tipo "dieta") con categorías, nunca con el texto de la IA.
4. Se archiva la dieta anterior y se guarda la nueva.
"""
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Dieta, PreferenciasDieta, Usuario
from app.schemas.dieta import (
    ComidaDietaOut, DiaDietaOut, DietaEstadoOut, DietaOut, OpcionOut, PorcionOut, PreferenciasDietaIn, PreferenciasDietaOut,
)
from app.services import consentimiento_service, dieta_ia, ia_uso_service, pesos_service
from app.services import dieta_alimentos as ali
from app.services import dieta_reglas as reglas
from app.services.errores import ErrorNegocio
from app.services.ia_cliente import ErrorIA

AVISO = ("Es una guía orientativa, no reemplaza a un nutricionista. Síguela solo si te sirve y consulta a un "
         "profesional si tienes dudas.")
EDAD_MINIMA = 18
MAX_RONDAS_IA = 2
MIN_SEG_PARA_INTENTO = 2.0
CATEGORIAS_RECHAZO = (
    ("formato JSON", "FORMATO"), ("no lo puede comer", "NO_PUEDE_COMER"), ("fuera del presupuesto", "FUERA_DE_LISTA"),
    ("menciona un alimento", "MENCIONA_PROHIBIDO"), ("las comidas deben ser", "COMIDAS"), ("no tiene proteína", "SIN_PROTEINA"),
    ("kcal", "CALORIAS"), ("g de proteína", "PROTEINA"), ("repetido", "REPETIDO"), ("está vacío", "VACIO"),
    ("falta el día", "FALTA_DIA"),
)


def categoria_rechazo(errores: list[str]) -> str:
    cats = sorted({c for e in errores for fragmento, c in CATEGORIAS_RECHAZO if fragmento in e}) or ["OTRO"]
    return f"RESPUESTA_INVALIDA[{','.join(cats)}]"


def preferencias(db: Session, usuario: Usuario) -> PreferenciasDieta | None:
    return db.scalar(select(PreferenciasDieta).where(PreferenciasDieta.usuario_id == usuario.id))


def activa(db: Session, usuario: Usuario) -> Dieta | None:
    return db.scalar(select(Dieta).where(Dieta.usuario_id == usuario.id, Dieta.estado == "activa")
                     .order_by(Dieta.version.desc()).limit(1))


def guardar_preferencias(db: Session, usuario: Usuario, datos: PreferenciasDietaIn) -> PreferenciasDieta:
    """Alergias y condición médica son datos de salud: solo con consentimiento. Hace commit."""
    consentimiento_service.exigir_consentimiento(usuario)
    p = preferencias(db, usuario)
    if p is None:
        p = PreferenciasDieta(usuario_id=usuario.id)
        db.add(p)
    for campo, valor in datos.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return p


def _peso_actual(usuario: Usuario) -> tuple[float | None, float | None]:
    perfil = pesos_service.perfil_fisico(usuario)
    return perfil.peso_kg, perfil.grasa_pct


def impedimento(usuario: Usuario, prefs: PreferenciasDieta | None) -> str | None:
    """Por qué no se puede armar una dieta (None si se puede)."""
    if not usuario.consentimiento_aceptado:
        return "Para sugerirte una dieta necesitamos tu consentimiento de datos de salud. Puedes darlo en Perfil → Privacidad."
    if usuario.edad is not None and usuario.edad < EDAD_MINIMA:
        return "No armamos dietas para menores de 18 años. Un nutricionista o tu médico pueden ayudarte."
    if prefs is not None and prefs.condicion_medica:
        return ("Con diabetes, problemas de riñón u otra condición médica, tu alimentación debe guiarla un profesional "
                "de salud. Por eso no te sugerimos una dieta aquí.")
    o = usuario.objetivo
    peso, _ = _peso_actual(usuario)
    if usuario.edad is None or usuario.altura_cm is None or peso is None or not (o and o.objetivo and o.minutos_por_sesion):
        return "Para calcular tu dieta completa tu edad, altura, peso y objetivo en tu perfil."
    if prefs is None:
        return "Cuéntanos tus alergias, lo que no comes y cuántas veces comes al día."
    return None


def _firma(usuario: Usuario, prefs: PreferenciasDieta) -> dict:
    peso, grasa = _peso_actual(usuario)
    o = usuario.objetivo
    return {
        "peso": peso, "grasa": grasa, "altura": usuario.altura_cm, "edad": usuario.edad, "sexo": usuario.sexo,
        "objetivo": o.objetivo, "nivel": o.nivel, "minutos": o.minutos_por_sesion,
        "preferencias": {"alergias": sorted(prefs.alergias), "no_come": sorted(prefs.no_come),
                         "comidas_por_dia": prefs.comidas_por_dia, "presupuesto": prefs.presupuesto},
    }


def contexto(usuario: Usuario, prefs: PreferenciasDieta) -> reglas.Contexto:
    peso, grasa = _peso_actual(usuario)
    o = usuario.objetivo
    alergias, no_come = set(prefs.alergias), set(prefs.no_come)
    return reglas.Contexto(
        metas=reglas.metas(peso, usuario.altura_cm, usuario.edad, usuario.sexo, grasa, o.objetivo, o.nivel,
                           o.minutos_por_sesion),
        momentos=list(reglas.MOMENTOS_POR_COMIDAS[prefs.comidas_por_dia]),
        permitidos=reglas.permitidos(alergias, no_come, prefs.presupuesto),
        alergias=alergias, no_come=no_come, objetivo=o.objetivo, peso_kg=peso,
    )


def _con_ia(db: Session, usuario: Usuario, ctx: reglas.Contexto, base: reglas.Propuesta) -> tuple[reglas.Propuesta | None, str | None, int]:
    """Pide la dieta a la IA (máximo 2 rondas dentro del tiempo). Devuelve (propuesta válida o None, modelo, rondas)."""
    cfg = get_settings()
    fin = time.perf_counter() + cfg.dieta_tiempo_max_seg
    errores_previos: list[str] = []
    rondas = 0
    while rondas < MAX_RONDAS_IA and fin - time.perf_counter() >= MIN_SEG_PARA_INTENTO:
        rondas += 1
        inicio = time.perf_counter()
        try:
            r = dieta_ia.proponer(ctx, base, errores_previos, fin - inicio)
        except ErrorIA as e:  # conexión, límite o tiempo: reintentar enseguida no lo arregla
            ia_uso_service.registrar(db, usuario.id, "dieta", modelo=cfg.ia_proveedor_efectivo, resultado="error",
                                     detalle=e.categoria, duracion_ms=int((time.perf_counter() - inicio) * 1000))
            break
        ms = int((time.perf_counter() - inicio) * 1000)
        correcciones: list[str] = []
        try:
            propuesta = dieta_ia.interpretar(r.datos)
            for comidas in propuesta.dias.values():
                correcciones += reglas.corregir_porciones(comidas)
            errores = reglas.revisar(propuesta, ctx)
        except dieta_ia.ErrorFormato as e:
            propuesta, errores = None, [str(e)]
        ia_uso_service.registrar(
            db, usuario.id, "dieta", modelo=r.modelo, resultado="rechazada" if errores else "ok",
            detalle=categoria_rechazo(errores) if errores else (f"{len(correcciones)} porciones ajustadas" if correcciones else None),
            tokens_entrada=r.tokens_entrada, tokens_salida=r.tokens_salida, duracion_ms=ms,
        )
        if not errores:
            propuesta.avisos = base.avisos
            return propuesta, r.modelo, rondas
        errores_previos = errores
    return None, None, rondas


def generar(db: Session, usuario: Usuario) -> Dieta:
    prefs = preferencias(db, usuario)
    motivo = impedimento(usuario, prefs)
    if motivo:
        raise ErrorNegocio(motivo, 400, "dieta_no_disponible")
    if not prefs.quiere_dieta:
        raise ErrorNegocio("Activa la dieta sugerida en tus preferencias para armarla.", 400, "dieta_desactivada")
    ctx = contexto(usuario, prefs)
    base = reglas.armar(ctx)
    propuesta, origen, modelo, rondas = base, "reglas", None, 0
    if ia_uso_service.disponible(db, usuario, "dieta"):
        ia, modelo_ia, rondas = _con_ia(db, usuario, ctx, base)
        if ia is not None:
            propuesta, origen, modelo = ia, "ia", modelo_ia

    anterior = activa(db, usuario)
    if anterior is not None:
        anterior.estado = "archivada"
    version = (db.scalar(select(func.max(Dieta.version)).where(Dieta.usuario_id == usuario.id)) or 0) + 1
    dieta = Dieta(
        usuario_id=usuario.id, version=version, estado="activa", origen=origen, modelo=modelo, ia_intentos=rondas,
        calorias_entreno=ctx.metas.kcal_entreno, calorias_descanso=ctx.metas.kcal_descanso, proteina_g=ctx.metas.proteina_g,
        explicacion=propuesta.explicacion or base.explicacion, avisos=propuesta.avisos,
        dias=dieta_ia.a_json(propuesta), parametros=_firma(usuario, prefs),
    )
    db.add(dieta)
    db.commit()
    db.refresh(dieta)
    return dieta


# ---------------- Salida ----------------
def _comida_out(c: dict) -> ComidaDietaOut:
    items = []
    for i in c.get("items", []):
        a = ali.POR_CODIGO.get(i["codigo"])
        if a is None:  # un alimento que se quitó del catálogo después
            continue
        n = float(i["porciones"])
        items.append(PorcionOut(codigo=a.codigo, texto=ali.texto_porcion(a, n), kcal=round(a.kcal * n),
                                proteina_g=round(a.proteina * n)))
    return ComidaDietaOut(
        momento=c["momento"], momento_nombre=reglas.NOMBRE_MOMENTO.get(c["momento"], c["momento"]), plato=c.get("plato", ""),
        items=items, kcal=sum(i.kcal for i in items), proteina_g=sum(i.proteina_g for i in items),
    )


def a_out(usuario: Usuario, prefs: PreferenciasDieta | None, d: Dieta) -> DietaOut:
    dias = []
    for tipo in reglas.TIPOS_DIA:
        comidas = [_comida_out(c) for c in d.dias.get(tipo, [])]
        dias.append(DiaDietaOut(
            tipo=tipo, meta_kcal=d.calorias_entreno if tipo == "entreno" else d.calorias_descanso,
            kcal=sum(c.kcal for c in comidas), proteina_g=sum(c.proteina_g for c in comidas), comidas=comidas,
        ))
    desactualizada = prefs is None or impedimento(usuario, prefs) is not None or _firma(usuario, prefs) != d.parametros
    return DietaOut(
        version=d.version, origen=d.origen, creada_at=d.creada_at, explicacion=d.explicacion, avisos=d.avisos,
        calorias_entreno=d.calorias_entreno, calorias_descanso=d.calorias_descanso, proteina_g=d.proteina_g,
        dias=dias, desactualizada=desactualizada,
    )


def estado(db: Session, usuario: Usuario) -> DietaEstadoOut:
    prefs = preferencias(db, usuario)
    motivo = impedimento(usuario, prefs)
    d = activa(db, usuario)
    return DietaEstadoOut(
        aviso=AVISO,
        preferencias=PreferenciasDietaOut.model_validate(prefs, from_attributes=True) if prefs else None,
        dieta=a_out(usuario, prefs, d) if d is not None and usuario.consentimiento_aceptado else None,
        puede_generar=motivo is None and bool(prefs and prefs.quiere_dieta),
        motivo=motivo,
        alergenos=[OpcionOut(codigo=c, nombre=n) for c, n in ali.ALERGENOS.items()],
        no_come=[OpcionOut(codigo=c, nombre=n) for c, n in ali.NO_COME.items()],
    )

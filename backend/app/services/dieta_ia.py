"""N4: la IA arma los platos DENTRO de lo que permiten las reglas (dieta_reglas.py), como con el plan.

- Solo puede usar códigos de la lista que ya excluye alergias, lo que no come y lo que se sale del presupuesto.
- Su respuesta se valida siempre (dieta_reglas.revisar); si falla, se le pide de nuevo diciéndole por qué y, si
  sigue fallando, queda la dieta de reglas.
Privacidad: a la IA se le envían el objetivo, las metas de calorías y proteína y la lista de alimentos permitidos.
Nunca las alergias, la condición médica, el peso, el nombre ni el correo.
"""
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.services import dieta_reglas as reglas
from app.services import ia_cliente
from app.services.ia_cliente import ErrorIA, RespuestaIA
from app.services.plan_reglas import TEXTO_OBJETIVO


class ErrorFormato(ValueError):
    """La respuesta no tiene el formato JSON fijo."""


class _ItemIA(BaseModel):
    codigo: str
    porciones: float = Field(gt=0)


class _ComidaIA(BaseModel):
    momento: str
    plato: str = Field(max_length=120)
    items: list[_ItemIA]


class _DietaIA(BaseModel):
    explicacion: str = Field(max_length=600)
    entreno: list[_ComidaIA]
    descanso: list[_ComidaIA]


def interpretar(datos: object) -> reglas.Propuesta:
    try:
        d = _DietaIA.model_validate(datos)
    except ValidationError as e:
        campos = ", ".join(".".join(str(x) for x in err["loc"]) for err in e.errors()[:5])
        raise ErrorFormato(f"formato JSON inválido ({campos or 'respuesta'})")
    dias = {
        tipo: [reglas.Comida(c.momento, c.plato.strip(), [reglas.Item(i.codigo, i.porciones) for i in c.items])
               for c in getattr(d, tipo)]
        for tipo in reglas.TIPOS_DIA
    }
    return reglas.Propuesta(d.explicacion.strip(), dias)


def a_json(p: reglas.Propuesta) -> dict:
    return {"explicacion": p.explicacion, **{
        tipo: [{"momento": c.momento, "plato": c.plato, "items": [{"codigo": i.codigo, "porciones": i.porciones} for i in c.items]}
               for c in comidas]
        for tipo, comidas in p.dias.items()
    }}


def _lista(ctx: reglas.Contexto) -> str:
    return "\n".join(
        f"- {a.codigo} | {a.nombre} | porción base: {a.singular.format(n='1')} | {a.kcal:g} kcal | {a.proteina:g} g proteína"
        f" | de {a.paso:g} en {a.paso:g}, máximo {a.maximo:g} | {', '.join(sorted(a.usos))}"
        for a in ctx.permitidos.values()
    )


def prompt(ctx: reglas.Contexto, base: reglas.Propuesta, errores_previos: list[str]) -> str:
    m = ctx.metas
    momentos = ", ".join(f"{x} ({reglas.NOMBRE_MOMENTO[x]})" for x in ctx.momentos)
    rechazo = ("\n\nTU RESPUESTA ANTERIOR FUE RECHAZADA por estos motivos; corrígelos:\n- " + "\n- ".join(errores_previos[:8])
               if errores_previos else "")
    propuesta = "; ".join(
        f"{tipo}/{c.momento}: " + ", ".join(f"{i.codigo} x{i.porciones:g}" for i in c.items)
        for tipo, comidas in base.dias.items() for c in comidas
    )
    return (
        "Eres nutricionista en Bolivia. Arma los platos de un día de entrenamiento y uno de descanso para una persona "
        f"cuyo objetivo es {TEXTO_OBJETIVO.get(ctx.objetivo, ctx.objetivo)}.\n\n"
        f"Metas: día de entrenamiento ~{m.kcal_entreno} kcal, día de descanso ~{m.kcal_descanso} kcal (±10 %), "
        f"y unos {m.proteina_g} g de proteína cada día.\n"
        f"Comidas de cada día, en este orden: {momentos}.\n\n"
        "Reglas que NO puedes cambiar:\n"
        "- Usa SOLO alimentos de esta lista (ya quitamos los que no puede comer):\n" + _lista(ctx) + "\n"
        "- `porciones` cuenta porciones base, respetando el paso y el máximo de cada alimento.\n"
        "- Desayuno, almuerzo y cena llevan una proteína (prot_principal o prot_ligera).\n"
        "- No repitas un alimento dentro de la misma comida. Varía entre el día de entrenamiento y el de descanso.\n"
        f"- Propuesta del sistema, que ya cumple las metas (mejórala si quieres): {propuesta}.\n\n"
        "Escribe en español simple:\n"
        '- "plato": nombre corto y casero del plato (máximo 8 palabras) que solo nombre alimentos que usaste.\n'
        '- "explicacion": máximo 2 frases sobre por qué esta dieta le sirve. No nombres alimentos fuera de la lista.'
        + rechazo
    )


def esquema(ctx: reglas.Contexto) -> dict:
    comida = {
        "type": "OBJECT",
        "properties": {
            "momento": {"type": "STRING", "enum": ctx.momentos},
            "plato": {"type": "STRING"},
            "items": {"type": "ARRAY", "items": {
                "type": "OBJECT",
                "properties": {"codigo": {"type": "STRING", "enum": sorted(ctx.permitidos)}, "porciones": {"type": "NUMBER"}},
                "required": ["codigo", "porciones"],
            }},
        },
        "required": ["momento", "plato", "items"],
    }
    return {
        "type": "OBJECT",
        "properties": {"explicacion": {"type": "STRING"}, "entreno": {"type": "ARRAY", "items": comida},
                       "descanso": {"type": "ARRAY", "items": comida}},
        "required": ["explicacion", "entreno", "descanso"],
    }


def _gemini(ctx: reglas.Contexto, base: reglas.Propuesta, errores: list[str], limite_seg: float) -> RespuestaIA:
    return ia_cliente.pedir_json([{"text": prompt(ctx, base, errores)}], esquema(ctx), limite_seg=limite_seg, temperatura=0.5)


def _simulada(ctx: reglas.Contexto, base: reglas.Propuesta, errores: list[str], limite_seg: float) -> tuple[str, dict]:
    """Sin internet: devuelve la dieta de reglas como si la hubiera armado la IA (para probar las pantallas)."""
    datos = a_json(base)
    datos["explicacion"] = "(IA simulada) " + base.explicacion
    return "simulada", datos


PROVEEDORES = {"gemini": _gemini, "simulada": _simulada}


def proponer(ctx: reglas.Contexto, base: reglas.Propuesta, errores: list[str], limite_seg: float) -> RespuestaIA:
    proveedor = PROVEEDORES.get(get_settings().ia_proveedor_efectivo)
    if proveedor is None:
        raise ErrorIA("IA_PROVEEDOR no válido (usa auto, gemini o simulada).")
    return ia_cliente.como_respuesta(proveedor(ctx, base, errores, limite_seg))


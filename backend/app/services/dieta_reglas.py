"""N4: reglas de la dieta sugerida. Fijan las metas, arman una dieta válida sin IA y revisan cualquier propuesta
(también la de la IA) antes de guardarla. La IA nunca decide qué es seguro: solo elige alimentos de la lista que ya
excluye alergias y lo que la persona no come, y su respuesta pasa por `revisar`.

BORRADOR para revisar con un nutricionista: factores de actividad, ajustes por objetivo, mínimos y proteína.
- Gasto en reposo: fórmula de Mifflin-St Jeor (peso, altura, edad, sexo).
- Día de descanso: reposo × 1,3. Día de entrenamiento: además, los minutos de la sesión.
- Bajar grasa: −20 % como máximo y nunca menos del gasto en reposo ni de un mínimo por sexo (sin dietas extremas).
- Proteína: g por kg del peso de referencia (progresion.peso_referencia), no del peso total.
"""
import re
from dataclasses import dataclass, field

from app.core.texto import sin_tildes
from app.services import dieta_alimentos as ali
from app.services import progresion

FACTOR_ACTIVIDAD_BASE = 1.3
KCAL_POR_MINUTO = {"principiante": 5, "intermedio": 6, "avanzado": 7}
AJUSTE_OBJETIVO = {"bajar_grasa": -0.20, "ganar_musculo": 0.10, "fuerza": 0.05, "resistencia": 0.0, "salud_general": 0.0}
MINIMO_KCAL = {"femenino": 1300, "masculino": 1600}
MINIMO_KCAL_DEFECTO = 1450
PROTEINA_G_KG = {"bajar_grasa": 1.8, "ganar_musculo": 1.8, "fuerza": 1.6, "resistencia": 1.4, "salud_general": 1.2}
TOLERANCIA_KCAL = 0.10  # la propuesta debe quedar a ±10 % de la meta del día
TOLERANCIA_PROTEINA = 0.90  # y llegar al 90 % de la proteína alcanzable

TIPOS_DIA = ("entreno", "descanso")
MOMENTOS_POR_COMIDAS = {
    3: ["desayuno", "almuerzo", "cena"],
    4: ["desayuno", "almuerzo", "merienda", "cena"],
    5: ["desayuno", "media_manana", "almuerzo", "merienda", "cena"],
}
NOMBRE_MOMENTO = {"desayuno": "Desayuno", "media_manana": "Media mañana", "almuerzo": "Almuerzo",
                  "merienda": "Merienda", "cena": "Cena"}
COMIDAS_PRINCIPALES = frozenset({"desayuno", "almuerzo", "cena"})
USOS_PROTEINA = frozenset({"prot_principal", "prot_ligera"})
# Cada lugar del plato admite uno o más usos ("a|b": si no queda nada de a, se prueba b).
ESTRUCTURA = {
    "desayuno": ("prot_ligera", "carb_desayuno", "fruta"),
    "media_manana": ("prot_ligera|merienda", "fruta"),
    "almuerzo": ("prot_principal", "carb_principal", "verdura", "grasa"),
    "merienda": ("prot_ligera|merienda", "carb_desayuno|fruta"),
    "cena": ("prot_principal", "carb_principal", "verdura"),
}
# Para ajustar calorías se mueven primero las porciones de energía, luego fruta y grasa.
USOS_AJUSTE_KCAL = ("carb_principal", "carb_desayuno", "fruta", "grasa")


@dataclass(frozen=True)
class Metas:
    kcal_entreno: int
    kcal_descanso: int
    proteina_g: int

    def kcal(self, tipo: str) -> int:
        return self.kcal_entreno if tipo == "entreno" else self.kcal_descanso


@dataclass
class Item:
    codigo: str
    porciones: float


@dataclass
class Comida:
    momento: str
    plato: str
    items: list[Item]


@dataclass
class Contexto:
    metas: Metas
    momentos: list[str]
    permitidos: dict[str, ali.Alimento]  # ya sin alergias, sin lo que no come y dentro del presupuesto
    alergias: set[str]
    no_come: set[str]
    objetivo: str
    peso_kg: float
    proteina_alcanzable: dict[str, float] = field(default_factory=dict)  # por tipo de día, la que logran las reglas


@dataclass
class Propuesta:
    explicacion: str
    dias: dict[str, list[Comida]]
    avisos: list[str] = field(default_factory=list)


# ---------------- Metas ----------------
def gasto_reposo(peso_kg: float, altura_cm: float, edad: int, sexo: str | None) -> float:
    """Mifflin-St Jeor. Sin sexo (u "otro"), el promedio de las dos constantes."""
    constante = {"masculino": 5, "femenino": -161}.get(sexo or "", -78)
    return 10 * peso_kg + 6.25 * altura_cm - 5 * edad + constante


def _redondear(kcal: float, a: int = 50) -> int:
    return int(round(kcal / a) * a)


def metas(peso_kg: float, altura_cm: float, edad: int, sexo: str | None, grasa_pct: float | None,
          objetivo: str, nivel: str | None, minutos: int) -> Metas:
    reposo = gasto_reposo(peso_kg, altura_cm, edad, sexo)
    ajuste = 1 + AJUSTE_OBJETIVO.get(objetivo, 0.0)
    minimo = max(MINIMO_KCAL.get(sexo or "", MINIMO_KCAL_DEFECTO), reposo)
    descanso = max(reposo * FACTOR_ACTIVIDAD_BASE * ajuste, minimo)
    entreno = max((reposo * FACTOR_ACTIVIDAD_BASE + minutos * KCAL_POR_MINUTO.get(nivel or "", 6)) * ajuste, minimo)
    referencia = progresion.peso_referencia(progresion.PerfilFisico(
        sexo=sexo, edad=edad, peso_kg=peso_kg, grasa_pct=grasa_pct, altura_cm=altura_cm,
    ))
    proteina = PROTEINA_G_KG.get(objetivo, 1.4) * referencia
    return Metas(kcal_entreno=_redondear(entreno), kcal_descanso=_redondear(descanso), proteina_g=_redondear(proteina, 5))


def permitidos(alergias: set[str], no_come: set[str], presupuesto: str) -> dict[str, ali.Alimento]:
    return {a.codigo: a for a in ali.ALIMENTOS if ali.permitido(a, alergias, no_come, presupuesto)}


# ---------------- Totales ----------------
def totales(comidas: list[Comida]) -> tuple[float, float]:
    kcal = prot = 0.0
    for c in comidas:
        for i in c.items:
            a = ali.POR_CODIGO.get(i.codigo)
            if a is not None:
                kcal += a.kcal * i.porciones
                prot += a.proteina * i.porciones
    return kcal, prot


def nombre_plato(items: list[Item]) -> str:
    nombres = [ali.POR_CODIGO[i.codigo].nombre for i in items if i.codigo in ali.POR_CODIGO][:3]
    if not nombres:
        return ""
    primero, resto = nombres[0][0].upper() + nombres[0][1:], nombres[1:]
    if not resto:
        return primero
    return f"{primero} con " + (resto[0] if len(resto) == 1 else f"{', '.join(resto[:-1])} y {resto[-1]}")


# ---------------- Dieta de reglas ----------------
def _elegir(ctx: Contexto, uso: str, turno: int, usados: set[str], repetir: bool) -> ali.Alimento | None:
    """Rota entre las opciones (en el orden del catálogo) para que entreno y descanso no sean iguales, sin repetir
    en el mismo día si hay otra opción. Sin otra opción, solo las comidas principales repiten."""
    opciones = [a for a in ctx.permitidos.values() if uso in a.usos]
    if not opciones:
        return None
    for k in range(len(opciones)):
        a = opciones[(turno + k) % len(opciones)]
        if a.codigo not in usados:
            return a
    return opciones[turno % len(opciones)] if repetir else None


def _ajustar(item: Item, paso: int) -> bool:
    """Sube (paso=+1) o baja (-1) una porción dentro de los límites del alimento. Devuelve si pudo."""
    a = ali.POR_CODIGO[item.codigo]
    nuevo = round(item.porciones + paso * a.paso, 2)
    if nuevo < a.paso - 1e-9 or nuevo > a.maximo + 1e-9:
        return False
    item.porciones = nuevo
    return True


def _con_uso(comidas: list[Comida], usos: tuple[str, ...] | frozenset[str]) -> list[Item]:
    return [i for c in comidas for i in c.items if ali.POR_CODIGO[i.codigo].usos & set(usos)]


def _armar_dia(ctx: Contexto, tipo: str, desfase: int) -> list[Comida]:
    usados: set[str] = set()
    cuenta: dict[str, int] = {}
    comidas = []
    for momento in ctx.momentos:
        items = []
        for lugar in ESTRUCTURA[momento]:
            a = None
            for uso in lugar.split("|"):
                a = _elegir(ctx, uso, desfase + cuenta.get(uso, 0), usados, repetir=momento in COMIDAS_PRINCIPALES)
                cuenta[uso] = cuenta.get(uso, 0) + 1
                if a is not None:
                    break
            if a is None or any(i.codigo == a.codigo for i in items):
                continue
            usados.add(a.codigo)
            items.append(Item(a.codigo, a.inicial))
        comidas.append(Comida(momento, nombre_plato(items), items))
    meta_kcal = ctx.metas.kcal(tipo)

    # 1) Proteína: se suben las palmas (y luego la proteína ligera) hasta llegar a la meta.
    for usos in (("prot_principal",), ("prot_ligera",)):
        progreso = True
        while totales(comidas)[1] < ctx.metas.proteina_g and progreso:
            progreso = False
            for i in sorted(_con_uso(comidas, usos), key=lambda i: i.porciones / ali.POR_CODIGO[i.codigo].maximo):
                if totales(comidas)[0] + ali.POR_CODIGO[i.codigo].kcal * ali.POR_CODIGO[i.codigo].paso > meta_kcal * 1.05:
                    continue  # sin pasarse de calorías
                if _ajustar(i, +1):
                    progreso = True
                    break
    # 2) Calorías: energía, fruta y grasa hasta acercarse a la meta; si sobra, se baja en el mismo orden.
    for uso in USOS_AJUSTE_KCAL:
        while totales(comidas)[0] < meta_kcal * 0.97:
            candidatos = sorted(_con_uso(comidas, (uso,)), key=lambda i: i.porciones)
            if not any(totales(comidas)[0] + ali.POR_CODIGO[i.codigo].kcal * ali.POR_CODIGO[i.codigo].paso
                       <= meta_kcal * 1.05 and _ajustar(i, +1) for i in candidatos):
                break
    for uso in reversed(USOS_AJUSTE_KCAL):
        while totales(comidas)[0] > meta_kcal * 1.05:
            candidatos = sorted(_con_uso(comidas, (uso,)), key=lambda i: -i.porciones)
            if not any(_ajustar(i, -1) for i in candidatos):
                break
    return comidas


def _litros_agua(peso_kg: float) -> str:
    return f"{round(peso_kg * 0.035, 1):g}".replace(".", ",")


def armar(ctx: Contexto) -> Propuesta:
    dias = {tipo: _armar_dia(ctx, tipo, desfase=2 * n) for n, tipo in enumerate(TIPOS_DIA)}
    ctx.proteina_alcanzable = {t: totales(c)[1] for t, c in dias.items()}
    m = ctx.metas
    avisos = [
        "Los días que entrenas, come algo con energía 1 a 2 horas antes (una fruta o pan) y, después, una comida con "
        "proteína.",
        f"Toma agua durante el día: unos {_litros_agua(ctx.peso_kg)} litros, más si entrenas con calor.",
    ]
    if min(ctx.proteina_alcanzable.values()) < m.proteina_g * TOLERANCIA_PROTEINA:
        avisos.append(f"Con lo que no comes cuesta llegar a la proteína que necesitas (unos {m.proteina_g} g al día). "
                      "Un nutricionista puede ayudarte a completarla.")
    if ctx.objetivo == "bajar_grasa":
        avisos.append("Bajar de a poco, de medio a un kilo por semana, es lo más sostenible.")
    explicacion = (
        f"Tu dieta apunta a unas {m.kcal_entreno} kcal los días que entrenas y {m.kcal_descanso} los de descanso, "
        f"con unos {m.proteina_g} g de proteína al día. Las porciones son caseras: una palma de carne, un puño de arroz."
    )
    return Propuesta(explicacion, dias, avisos)


# ---------------- Revisión (para la IA y para las reglas) ----------------
def _menciona(texto: str, palabras: set[str]) -> str | None:
    limpio = sin_tildes(texto)
    return next((p for p in sorted(palabras) if re.search(rf"\b{re.escape(p)}\b", limpio)), None)


def palabras_prohibidas(ctx: Contexto) -> set[str]:
    return {p for c in ctx.alergias | ctx.no_come for p in ali.PALABRAS.get(c, ())}


def corregir_porciones(comidas: list[Comida]) -> list[str]:
    """Lleva cada porción al paso y máximo del alimento (la IA a veces escribe 1,3 huevos). Devuelve qué corrigió."""
    correcciones = []
    for c in comidas:
        for i in c.items:
            a = ali.POR_CODIGO.get(i.codigo)
            if a is None:
                continue
            nuevo = min(max(round(i.porciones / a.paso) * a.paso, a.paso), a.maximo)
            if abs(nuevo - i.porciones) > 1e-6:
                correcciones.append(f"{i.codigo}: porción ajustada")
                i.porciones = nuevo
    return correcciones


def revisar(p: Propuesta, ctx: Contexto) -> list[str]:
    errores: list[str] = []
    prohibidas = palabras_prohibidas(ctx)
    mencion = _menciona(p.explicacion, prohibidas)
    if mencion:
        errores.append(f"la explicación menciona un alimento que no puede comer ({mencion})")
    for tipo in TIPOS_DIA:
        comidas = p.dias.get(tipo)
        if not comidas:
            errores.append(f"falta el día de {tipo}")
            continue
        if [c.momento for c in comidas] != ctx.momentos:
            errores.append(f"día de {tipo}: las comidas deben ser, en orden: {', '.join(ctx.momentos)}")
        for c in comidas:
            codigos = [i.codigo for i in c.items]
            if not codigos:
                errores.append(f"día de {tipo}, {c.momento}: está vacío")
            if len(set(codigos)) != len(codigos):
                errores.append(f"día de {tipo}, {c.momento}: un alimento está repetido")
            for cod in codigos:
                if cod not in ctx.permitidos:
                    a = ali.POR_CODIGO.get(cod)
                    seguro = a is not None and ali.seguro(a, ctx.alergias, ctx.no_come)
                    errores.append(f"{cod}: {'fuera del presupuesto o de la lista' if seguro else 'no lo puede comer'}")
            if c.momento in COMIDAS_PRINCIPALES and not any(
                ali.POR_CODIGO[x].usos & USOS_PROTEINA for x in codigos if x in ctx.permitidos
            ):
                errores.append(f"día de {tipo}, {c.momento}: no tiene proteína")
            mencion = _menciona(c.plato, prohibidas)
            if mencion:
                errores.append(f"día de {tipo}, {c.momento}: el nombre del plato menciona un alimento que no puede comer ({mencion})")
        kcal, prot = totales(comidas)
        meta = ctx.metas.kcal(tipo)
        if abs(kcal - meta) > meta * TOLERANCIA_KCAL:
            errores.append(f"día de {tipo}: suma {round(kcal)} kcal y debe estar cerca de {meta} (±10 %)")
        minima = min(ctx.metas.proteina_g, ctx.proteina_alcanzable.get(tipo, ctx.metas.proteina_g)) * TOLERANCIA_PROTEINA
        if prot < minima:
            errores.append(f"día de {tipo}: tiene {round(prot)} g de proteína y necesita al menos {round(minima)} g")
    return errores

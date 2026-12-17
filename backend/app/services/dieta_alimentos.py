"""N4: alimentos que puede usar la dieta, con porciones caseras ("una palma", "un puño") y comida local.

BORRADOR: calorías y proteínas son aproximadas (alimento cocido, porción típica) y debe revisarlas un nutricionista
antes del lanzamiento. Para cambiar un valor basta con editar esta lista; los totales se recalculan siempre desde aquí.

`usos` dice en qué lugar de un plato encaja cada alimento:
- prot_principal: la proteína del almuerzo o la cena (una palma).
- prot_ligera: proteína de desayuno y meriendas (huevo, lácteos).
- carb_principal / carb_desayuno: la porción de energía (puño de arroz, pan).
- fruta, verdura, grasa; merienda: lo que sirve de merienda si no hay proteína ligera.
"""
from dataclasses import dataclass, field

ALERGENOS = {
    "gluten": "Gluten (trigo, avena)", "lacteos": "Lácteos", "huevo": "Huevo", "pescado": "Pescado",
    "mariscos": "Mariscos", "mani": "Maní", "frutos_secos": "Nueces y almendras", "soya": "Soya",
}
NO_COME = {
    "carne_roja": "Carne de res", "cerdo": "Cerdo", "pollo": "Pollo", "pescado": "Pescado", "mariscos": "Mariscos",
    "huevo": "Huevo", "lacteos": "Lácteos", "legumbres": "Legumbres (lentejas, frijoles)",
}
# Palabras que delatan un alimento en un texto libre de la IA (nombre del plato o explicación). Si aparecen y la
# persona es alérgica o no lo come, la respuesta se rechaza aunque los códigos elegidos sean válidos.
PALABRAS = {
    "gluten": ("trigo", "pan", "marraqueta", "fideo", "fideos", "avena", "harina", "cebada"),
    "lacteos": ("leche", "queso", "yogur", "yogurt", "mantequilla", "lacteo", "lacteos"),
    "huevo": ("huevo", "huevos", "omelette", "tortilla de huevo"),
    "pescado": ("pescado", "trucha", "atun", "sabalo", "pejerrey", "surubi"),
    "mariscos": ("marisco", "mariscos", "camaron", "camarones"),
    "mani": ("mani",),
    "frutos_secos": ("nuez", "nueces", "almendra", "almendras", "castana", "castanas"),
    "soya": ("soya", "soja", "tofu"),
    "carne_roja": ("carne de res", "res", "bife", "picana", "charque", "silpancho"),
    "cerdo": ("cerdo", "chancho", "fricase", "chicharron"),
    "pollo": ("pollo",),
    "legumbres": ("lenteja", "lentejas", "frijol", "frijoles", "poroto", "porotos", "garbanzo", "garbanzos"),
}
PRESUPUESTO_MAX = {"bajo": 1, "medio": 2, "alto": 3}


@dataclass(frozen=True)
class Alimento:
    codigo: str
    nombre: str  # en minúscula, para armar el nombre del plato
    usos: frozenset[str]
    kcal: float  # por porción base
    proteina: float  # gramos por porción base
    singular: str  # "{n} palma de pollo" (n = cantidad de porciones base)
    plural: str
    paso: float = 0.5
    maximo: float = 3
    inicial: float = 1
    alergenos: frozenset[str] = field(default_factory=frozenset)
    tipo: str | None = None  # para "no como": carne_roja, cerdo, pollo, pescado, huevo, lacteos, legumbres
    costo: int = 1  # 1 barato, 2 medio, 3 caro


def _a(codigo, nombre, usos, kcal, proteina, singular, plural, **kw) -> Alimento:
    return Alimento(codigo, nombre, frozenset(usos.split()), kcal, proteina, singular, plural,
                    alergenos=frozenset(kw.pop("alergenos", "").split()), **kw)


ALIMENTOS: tuple[Alimento, ...] = (
    # Proteína del almuerzo y la cena (1 porción = una palma, ~120 g cocido)
    _a("POLLO", "pollo a la plancha", "prot_principal", 165, 31, "{n} palma de pollo", "{n} palmas de pollo",
       tipo="pollo", costo=1),
    _a("CARNE_RES", "carne de res magra", "prot_principal", 200, 26, "{n} palma de carne de res", "{n} palmas de carne de res",
       tipo="carne_roja", costo=2),
    _a("CERDO", "lomo de cerdo", "prot_principal", 200, 27, "{n} palma de lomo de cerdo", "{n} palmas de lomo de cerdo",
       tipo="cerdo", costo=2),
    _a("TRUCHA", "trucha", "prot_principal", 170, 24, "{n} palma de trucha", "{n} palmas de trucha",
       alergenos="pescado", tipo="pescado", costo=3),
    _a("ATUN", "atún en agua", "prot_principal", 200, 44, "{n} lata de atún en agua",
       "{n} latas de atún en agua", inicial=0.5, maximo=1, alergenos="pescado", tipo="pescado", costo=2),
    _a("LENTEJAS", "lentejas", "prot_principal", 170, 13, "{n} puño de lentejas", "{n} puños de lentejas",
       tipo="legumbres", costo=1),
    _a("FRIJOL", "frijoles", "prot_principal", 180, 11, "{n} puño de frijoles", "{n} puños de frijoles",
       tipo="legumbres", costo=1),
    _a("SOYA", "carne de soya", "prot_principal", 110, 15, "{n} puño de carne de soya", "{n} puños de carne de soya",
       alergenos="soya", tipo="legumbres", costo=1),
    # Proteína ligera (desayuno y meriendas)
    _a("HUEVO", "huevos", "prot_ligera", 75, 6, "{n} huevo", "{n} huevos", paso=1, maximo=4, inicial=2,
       alergenos="huevo", tipo="huevo", costo=1),
    _a("QUESO", "queso fresco", "prot_ligera", 75, 5.5, "{n} tajada de queso fresco", "{n} tajadas de queso fresco",
       paso=1, maximo=3, inicial=2, alergenos="lacteos", tipo="lacteos", costo=1),
    _a("YOGUR", "yogur natural", "prot_ligera", 120, 8, "{n} vaso de yogur natural", "{n} vasos de yogur natural",
       maximo=2, alergenos="lacteos", tipo="lacteos", costo=2),
    _a("LECHE", "leche", "prot_ligera", 120, 6.5, "{n} vaso de leche", "{n} vasos de leche", maximo=2,
       alergenos="lacteos", tipo="lacteos", costo=1),
    # Energía del almuerzo y la cena (1 porción = un puño)
    _a("ARROZ", "arroz", "carb_principal", 190, 4, "{n} puño de arroz", "{n} puños de arroz", costo=1),
    _a("QUINUA", "quinua", "carb_principal", 180, 6.5, "{n} puño de quinua", "{n} puños de quinua", costo=2),
    _a("PAPA", "papa", "carb_principal", 115, 3, "{n} papa mediana", "{n} papas medianas", paso=1, costo=1),
    _a("CHUNO", "chuño", "carb_principal", 160, 1.5, "{n} puño de chuño", "{n} puños de chuño", costo=1),
    _a("FIDEO", "fideo", "carb_principal", 200, 7, "{n} puño de fideo", "{n} puños de fideo", alergenos="gluten", costo=1),
    _a("CAMOTE", "camote", "carb_principal", 130, 2, "{n} camote mediano", "{n} camotes medianos", paso=1, costo=1),
    _a("CHOCLO", "choclo", "carb_principal", 120, 4, "{n} choclo", "{n} choclos", paso=1, maximo=2, costo=1),
    # Energía del desayuno y meriendas
    _a("MARRAQUETA", "marraqueta", "carb_desayuno", 150, 5, "{n} marraqueta", "{n} marraquetas", maximo=2,
       alergenos="gluten", costo=1),
    _a("AVENA", "avena", "carb_desayuno", 300, 10, "{n} taza de avena (cruda)", "{n} tazas de avena (cruda)",
       inicial=0.5, maximo=1, alergenos="gluten", costo=1),
    _a("PAN_INTEGRAL", "pan integral", "carb_desayuno", 140, 6, "{n} pan integral", "{n} panes integrales", maximo=2,
       alergenos="gluten", costo=2),
    _a("TOSTADA_ARROZ", "galletas de arroz", "carb_desayuno", 70, 1.5, "{n} galleta de arroz", "{n} galletas de arroz",
       paso=1, maximo=4, inicial=2, costo=2),
    # Fruta (1 porción = una unidad o una taza)
    _a("PLATANO", "plátano", "fruta", 105, 1.3, "{n} plátano", "{n} plátanos", paso=1, maximo=2, costo=1),
    _a("MANZANA", "manzana", "fruta", 80, 0.4, "{n} manzana", "{n} manzanas", paso=1, maximo=2, costo=1),
    _a("PAPAYA", "papaya", "fruta", 60, 0.7, "{n} taza de papaya", "{n} tazas de papaya", paso=1, maximo=2, costo=1),
    _a("MANDARINA", "mandarina", "fruta", 35, 0.5, "{n} mandarina", "{n} mandarinas", paso=1, maximo=3, inicial=2, costo=1),
    _a("PINA", "piña", "fruta", 80, 0.9, "{n} taza de piña", "{n} tazas de piña", paso=1, maximo=2, costo=2),
    _a("FRUTILLA", "frutillas", "fruta", 50, 1, "{n} taza de frutillas", "{n} tazas de frutillas", paso=1, maximo=2, costo=2),
    # Verdura (1 porción = dos puños)
    _a("ENSALADA", "ensalada de lechuga y tomate", "verdura", 40, 2, "{n} plato de ensalada de lechuga y tomate",
       "{n} platos de ensalada de lechuga y tomate", paso=1, maximo=2, costo=1),
    _a("VERDURAS_COCIDAS", "verduras cocidas", "verdura", 60, 2, "{n} plato de verduras cocidas (zanahoria, vainita)",
       "{n} platos de verduras cocidas (zanahoria, vainita)", paso=1, maximo=2, costo=1),
    _a("BROCOLI", "brócoli", "verdura", 50, 4, "{n} plato de brócoli", "{n} platos de brócoli", paso=1, maximo=2, costo=2),
    _a("SOPA_VERDURAS", "sopa de verduras", "verdura", 90, 3, "{n} plato de sopa de verduras", "{n} platos de sopa de verduras",
       paso=1, maximo=1, costo=1),
    # Grasa (1 porción = un pulgar)
    _a("PALTA", "palta", "grasa merienda", 80, 1, "{n} cuarto de palta", "{n} cuartos de palta", paso=1, maximo=2, costo=2),
    _a("ACEITE", "aceite", "grasa", 40, 0, "{n} cucharadita de aceite", "{n} cucharaditas de aceite", paso=1, maximo=3,
       costo=1),
    _a("MANI", "maní", "grasa merienda", 170, 7, "{n} puñadito de maní", "{n} puñaditos de maní", maximo=1, alergenos="mani", costo=1),
    _a("NUECES", "nueces", "grasa merienda", 180, 4, "{n} puñadito de nueces", "{n} puñaditos de nueces", maximo=1,
       alergenos="frutos_secos", costo=3),
)
POR_CODIGO = {a.codigo: a for a in ALIMENTOS}


def permitido(a: Alimento, alergias: set[str], no_come: set[str], presupuesto: str) -> bool:
    return not (a.alergenos & alergias) and a.tipo not in no_come and a.costo <= PRESUPUESTO_MAX.get(presupuesto, 2)


def seguro(a: Alimento, alergias: set[str], no_come: set[str]) -> bool:
    """Sin mirar el presupuesto: lo que nunca puede aparecer (alergias y lo que no come)."""
    return not (a.alergenos & alergias) and a.tipo not in no_come


def cantidad(n: float) -> str:
    """0.5 → "½", 1.5 → "1½", 2 → "2"."""
    entero, medio = int(n), abs(n - int(n) - 0.5) < 1e-6
    if medio:
        return f"{entero}½" if entero else "½"
    return str(int(round(n)))


def texto_porcion(a: Alimento, n: float) -> str:
    plantilla = a.singular if n <= 1 else a.plural
    return plantilla.format(n=cantidad(n))

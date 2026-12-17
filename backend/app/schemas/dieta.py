"""N4: dieta sugerida (orientativa: la persona decide si la sigue)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Alergeno = Literal["gluten", "lacteos", "huevo", "pescado", "mariscos", "mani", "frutos_secos", "soya"]
NoCome = Literal["carne_roja", "cerdo", "pollo", "pescado", "mariscos", "huevo", "lacteos", "legumbres"]
Presupuesto = Literal["bajo", "medio", "alto"]
TipoDia = Literal["entreno", "descanso"]


class PreferenciasDietaIn(BaseModel):
    quiere_dieta: bool = True
    alergias: list[Alergeno] = Field(default_factory=list, max_length=8)
    no_come: list[NoCome] = Field(default_factory=list, max_length=8)
    comidas_por_dia: int = Field(default=4, ge=3, le=5)
    presupuesto: Presupuesto = "medio"
    condicion_medica: bool = False

    @field_validator("alergias", "no_come")
    @classmethod
    def _sin_repetidos(cls, v: list[str]) -> list[str]:
        return sorted(set(v))


class PreferenciasDietaOut(PreferenciasDietaIn):
    pass


class OpcionOut(BaseModel):
    codigo: str
    nombre: str


class PorcionOut(BaseModel):
    codigo: str
    texto: str  # "1½ palmas de pollo"
    kcal: int
    proteina_g: int


class ComidaDietaOut(BaseModel):
    momento: str
    momento_nombre: str
    plato: str
    items: list[PorcionOut]
    kcal: int
    proteina_g: int


class DiaDietaOut(BaseModel):
    tipo: TipoDia
    meta_kcal: int
    kcal: int
    proteina_g: int
    comidas: list[ComidaDietaOut]


class DietaOut(BaseModel):
    version: int
    origen: Literal["ia", "reglas"]
    creada_at: datetime
    explicacion: str
    avisos: list[str]
    calorias_entreno: int
    calorias_descanso: int
    proteina_g: int
    dias: list[DiaDietaOut]
    desactualizada: bool  # cambió el peso, el objetivo o las preferencias desde que se armó


class DietaEstadoOut(BaseModel):
    aviso: str
    preferencias: PreferenciasDietaOut | None
    dieta: DietaOut | None
    puede_generar: bool
    motivo: str | None  # por qué no se puede (sin consentimiento, menor de edad, condición médica, faltan datos)
    alergenos: list[OpcionOut]
    no_come: list[OpcionOut]

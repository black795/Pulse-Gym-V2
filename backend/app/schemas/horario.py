"""N5: horario de cada día de la semana (gym, cardio, comidas y otras actividades)."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.plan import DiaSemana

TipoActividad = Literal["gym", "cardio", "comida", "otro"]
Momento = Literal["desayuno", "media_manana", "almuerzo", "merienda", "cena"]
MAX_ACTIVIDADES_DIA = 12


class HorarioItemIn(BaseModel):
    hora: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="HH:MM, 24 horas")
    tipo: TipoActividad
    comida: Momento | None = None
    titulo: str | None = Field(default=None, max_length=60)
    minutos: int | None = Field(default=None, ge=5, le=240)

    @field_validator("titulo")
    @classmethod
    def _sin_espacios(cls, v: str | None) -> str | None:
        return (v or "").strip() or None

    @model_validator(mode="after")
    def _coherente(self) -> "HorarioItemIn":
        if self.tipo == "comida" and self.comida is None:
            raise ValueError("Elige qué comida es (desayuno, almuerzo…).")
        if self.tipo != "comida":
            self.comida = None
        if self.tipo == "otro" and not self.titulo:
            raise ValueError("Escribe qué actividad es.")
        return self


class HorarioDiaIn(BaseModel):
    items: list[HorarioItemIn] = Field(default_factory=list, max_length=MAX_ACTIVIDADES_DIA)
    # Copiar el mismo horario a otros días (los reemplaza).
    copiar_a: list[DiaSemana] = Field(default_factory=list, max_length=7)

    @model_validator(mode="after")
    def _un_gym(self) -> "HorarioDiaIn":
        if sum(i.tipo == "gym" for i in self.items) > 1:
            raise ValueError("Pon una sola hora de gym por día.")
        return self


class HorarioItemOut(HorarioItemIn):
    id: int


class HorarioOut(BaseModel):
    dias: dict[DiaSemana, list[HorarioItemOut]]

"""N4 (dieta) y N5 (horario del día). Son tablas nuevas: `create_all` las crea al arrancar, sin migraciones.

- PreferenciasDieta y Dieta son datos de salud (alergias, condición médica): solo con consentimiento, y se borran
  al retirarlo (consentimiento_service.borrar_datos_sensibles).
- HorarioItem no es sensible: horas del gym, del cardio y de las comidas de cada día de la semana.
"""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ahora


class PreferenciasDieta(Base):
    __tablename__ = "preferencias_dieta"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"), unique=True)
    quiere_dieta: Mapped[bool] = mapped_column(Boolean, default=True)
    alergias: Mapped[list] = mapped_column(JSON, default=list)  # códigos de dieta_alimentos.ALERGENOS
    no_come: Mapped[list] = mapped_column(JSON, default=list)  # códigos de dieta_alimentos.NO_COME
    comidas_por_dia: Mapped[int] = mapped_column(Integer, default=4)
    presupuesto: Mapped[str] = mapped_column(String(10), default="medio")  # bajo | medio | alto
    # Diabetes, problemas de riñón u otra condición: no se arma dieta, se deriva a un profesional.
    condicion_medica: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=ahora, onupdate=ahora, server_default=func.now())


class Dieta(Base):
    """Una versión de la dieta sugerida. Como el plan, nunca se sobrescribe: generar otra archiva la anterior."""

    __tablename__ = "dieta"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    estado: Mapped[str] = mapped_column(String(10), default="activa")  # activa | archivada
    origen: Mapped[str] = mapped_column(String(10))  # ia | reglas
    modelo: Mapped[str | None] = mapped_column(String(60))
    ia_intentos: Mapped[int] = mapped_column(Integer, default=0)
    calorias_entreno: Mapped[int] = mapped_column(Integer)
    calorias_descanso: Mapped[int] = mapped_column(Integer)
    proteina_g: Mapped[int] = mapped_column(Integer)
    explicacion: Mapped[str] = mapped_column(Text)
    avisos: Mapped[list] = mapped_column(JSON, default=list)
    # {"entreno": [{"momento", "plato", "items": [{"codigo", "porciones"}]}], "descanso": [...]}
    dias: Mapped[dict] = mapped_column(JSON, default=dict)
    parametros: Mapped[dict] = mapped_column(JSON, default=dict)  # con qué datos se armó (para saber si quedó vieja)
    creada_at: Mapped[datetime] = mapped_column(DateTime, default=ahora, server_default=func.now())


class HorarioItem(Base):
    """Una actividad a una hora en un día de la semana: gym, cardio (ej. trote), una comida u otra cosa."""

    __tablename__ = "horario_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"), index=True)
    dia_semana: Mapped[str] = mapped_column(String(10))
    hora: Mapped[str] = mapped_column(String(5))  # "HH:MM" (24 h): se ordena bien como texto
    tipo: Mapped[str] = mapped_column(String(10))  # gym | cardio | comida | otro
    comida: Mapped[str | None] = mapped_column(String(15))  # desayuno | media_manana | almuerzo | merienda | cena
    titulo: Mapped[str | None] = mapped_column(String(60))
    minutos: Mapped[int | None] = mapped_column(Integer)

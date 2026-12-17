"""Importar todos los modelos aquí hace que SQLAlchemy los conozca al crear las tablas."""
from app.models.catalogo import (
    Ejercicio, EjercicioContraindicacion, EjercicioMaquina, EjercicioMusculo, GrupoMuscular,
    MaquinaCatalogo, MaquinaFotoRef, MaquinaPropuesta, ZonaLesion,
)
from app.models.gym import FotoMaquina, Gym, GymMaquina, ReconocimientoIA
from app.models.ia import LlamadaIA
from app.models.nutricion import Dieta, HorarioItem, PreferenciasDieta
from app.models.plan import AdaptacionDia, Rutina, RutinaDia, RutinaEjercicio
from app.models.sesion import SerieRegistrada, SesionEjercicio, SesionEntreno
from app.models.seguridad import IntentoLogin, RecuperacionPassword
from app.models.usuario import Lesion, Medicion, Usuario, UsuarioObjetivo

__all__ = [
    "AdaptacionDia", "Dieta", "Ejercicio", "EjercicioContraindicacion", "EjercicioMaquina", "EjercicioMusculo", "FotoMaquina",
    "GrupoMuscular", "Gym", "GymMaquina", "HorarioItem", "IntentoLogin", "Lesion", "LlamadaIA", "MaquinaCatalogo", "MaquinaFotoRef",
    "MaquinaPropuesta", "Medicion", "PreferenciasDieta", "ReconocimientoIA", "RecuperacionPassword", "Rutina", "RutinaDia", "RutinaEjercicio",
    "SerieRegistrada", "SesionEjercicio", "SesionEntreno",
    "Usuario", "UsuarioObjetivo", "ZonaLesion",
]

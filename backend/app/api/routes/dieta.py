from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import usuario_actual
from app.db.session import get_db
from app.models import Usuario
from app.schemas.dieta import DietaEstadoOut, PreferenciasDietaIn
from app.services import dieta_service as svc

router = APIRouter(tags=["Dieta"])


@router.get("/dieta", response_model=DietaEstadoOut)
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    return svc.estado(db, usuario)


@router.put("/dieta/preferencias", response_model=DietaEstadoOut)
def preferencias(datos: PreferenciasDietaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """Alergias, lo que no come, comidas al día, presupuesto y si tiene una condición médica (requiere consentimiento)."""
    svc.guardar_preferencias(db, usuario, datos)
    return svc.estado(db, usuario)


@router.post("/dieta/generar", response_model=DietaEstadoOut)
def generar(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """La app lo llama junto con el plan (o al pedir otra dieta). Con IA si hay cupo; si no, con reglas."""
    svc.generar(db, usuario)
    return svc.estado(db, usuario)

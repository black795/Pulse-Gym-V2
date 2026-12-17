from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import usuario_actual
from app.db.session import get_db
from app.models import Usuario
from app.schemas.horario import HorarioDiaIn, HorarioOut
from app.schemas.plan import DiaSemana
from app.services import horario_service as svc

router = APIRouter(tags=["Horario"])


@router.get("/horario", response_model=HorarioOut)
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    return svc.ver(db, usuario)


@router.put("/horario/{dia}", response_model=HorarioOut)
def guardar_dia(dia: DiaSemana, datos: HorarioDiaIn, db: Session = Depends(get_db),
                usuario: Usuario = Depends(usuario_actual)):
    """Reemplaza las actividades de ese día (y de los días de `copiar_a`)."""
    return svc.guardar_dia(db, usuario, dia, datos)

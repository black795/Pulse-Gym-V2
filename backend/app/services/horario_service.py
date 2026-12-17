"""N5: horario de la semana. Cada día se guarda completo (reemplaza lo anterior) y puede copiarse a otros días.
`guardar_dia` hace commit."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import HorarioItem, Usuario
from app.models.plan import DIAS_SEMANA
from app.schemas.horario import HorarioDiaIn, HorarioItemOut, HorarioOut


def ver(db: Session, usuario: Usuario) -> HorarioOut:
    filas = db.scalars(
        select(HorarioItem).where(HorarioItem.usuario_id == usuario.id).order_by(HorarioItem.hora, HorarioItem.id)
    )
    dias: dict[str, list[HorarioItemOut]] = {d: [] for d in DIAS_SEMANA}
    for f in filas:
        dias[f.dia_semana].append(HorarioItemOut(
            id=f.id, hora=f.hora, tipo=f.tipo, comida=f.comida, titulo=f.titulo, minutos=f.minutos,
        ))
    return HorarioOut(dias=dias)


def guardar_dia(db: Session, usuario: Usuario, dia: str, datos: HorarioDiaIn) -> HorarioOut:
    destinos = list(dict.fromkeys([dia, *datos.copiar_a]))
    db.execute(delete(HorarioItem).where(HorarioItem.usuario_id == usuario.id, HorarioItem.dia_semana.in_(destinos)))
    for d in destinos:
        for i in datos.items:
            db.add(HorarioItem(usuario_id=usuario.id, dia_semana=d, hora=i.hora, tipo=i.tipo, comida=i.comida,
                               titulo=i.titulo, minutos=i.minutos))
    db.commit()
    return ver(db, usuario)

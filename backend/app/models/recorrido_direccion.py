from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.direccion import Direccion
    from app.models.recorrido import Recorrido


class RecorridoDireccion(Base):
    __tablename__ = "recorrido_direcciones"
    __table_args__ = (
        UniqueConstraint(
            "recorrido_id",
            "direccion_id",
            name="recorrido_direccion_unica",
        ),
        CheckConstraint(
            "estado_visita IN ('pendiente', 'visitado', 'omitido')",
            name="estado_visita_valido",
        ),
        CheckConstraint("orden_visita >= 0", name="orden_visita_no_negativo"),
        Index(
            "ix_recorrido_direcciones_recorrido_estado_orden",
            "recorrido_id",
            "estado_visita",
            "orden_visita",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    recorrido_id: Mapped[int] = mapped_column(
        ForeignKey("recorridos.id", ondelete="CASCADE"),
        nullable=False,
    )
    direccion_id: Mapped[int] = mapped_column(
        ForeignKey("direcciones.id", ondelete="RESTRICT"),
        nullable=False,
    )
    orden_visita: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    estado_visita: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pendiente",
        server_default="pendiente",
    )
    fecha_visita: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    recorrido: Mapped[Recorrido] = relationship(
        "Recorrido",
        back_populates="destinos",
    )
    direccion: Mapped[Direccion] = relationship(
        "Direccion",
        back_populates="recorridos",
    )

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class CorreccionCalculo(Base):
    """Solicitud de corrección de un cálculo histórico.

    Es la fila de flujo de trabajo: cambia de estado (propuesta, aprobada,
    aplicada, rechazada, revertida). Cada cambio queda registrado en
    ``correccion_eventos``. No modifica el cálculo original.
    """

    __tablename__ = "correcciones_calculo"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('propuesta', 'aprobada', 'aplicada', 'rechazada', "
            "'revertida')",
            name="estado_valido",
        ),
        Index("ix_correcciones_calculo_estado", "estado"),
        Index("ix_correcciones_calculo_original", "calculo_original_id"),
        Index("ix_correcciones_calculo_recorrido", "recorrido_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    recorrido_id: Mapped[int | None] = mapped_column(
        ForeignKey("recorridos.id", ondelete="SET NULL"),
        nullable=True,
    )
    calculo_original_id: Mapped[int] = mapped_column(
        ForeignKey("recorrido_calculos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    calculo_corregido_id: Mapped[int | None] = mapped_column(
        ForeignKey("recorrido_calculos.id", ondelete="RESTRICT"),
        nullable=True,
    )

    estado: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="propuesta",
        server_default="propuesta",
    )
    motivo: Mapped[str] = mapped_column(Text, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text)
    regla_original: Mapped[str] = mapped_column(Text, nullable=False)
    regla_corregida: Mapped[str] = mapped_column(Text, nullable=False)
    diff: Mapped[str] = mapped_column(Text, nullable=False)

    solicitado_por: Mapped[str] = mapped_column(String(100), nullable=False)
    aprobado_por: Mapped[str | None] = mapped_column(String(100))
    aplicado_por: Mapped[str | None] = mapped_column(String(100))
    revertido_por: Mapped[str | None] = mapped_column(String(100))

    fecha_solicitud: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    fecha_aprobacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    fecha_aplicacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    fecha_reversion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.recorrido_direccion import RecorridoDireccion


class Recorrido(TimestampMixin, Base):
    __tablename__ = "recorridos"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('borrador', 'planificado', 'en_curso', 'pausado', "
            "'finalizado', 'cancelado')",
            name="estado_valido",
        ),
        CheckConstraint(
            "modalidad IN ('distancia', 'tiempo')",
            name="modalidad_valida",
        ),
        CheckConstraint(
            "latitud_origen >= -90 AND latitud_origen <= 90",
            name="latitud_origen_valida",
        ),
        CheckConstraint(
            "longitud_origen >= -180 AND longitud_origen <= 180",
            name="longitud_origen_valida",
        ),
        CheckConstraint("version >= 1", name="version_positiva"),
        Index("ix_recorridos_estado", "estado"),
        Index("ix_recorridos_fecha_creacion", "fecha_creacion"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    latitud_origen: Mapped[float] = mapped_column(Float, nullable=False)
    longitud_origen: Mapped[float] = mapped_column(Float, nullable=False)
    estado: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="borrador",
        server_default="borrador",
    )
    modalidad: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="distancia",
        server_default="distancia",
    )
    volver_origen: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )
    distancia_total: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    tiempo_estimado: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )
    ultima_latitud: Mapped[float | None] = mapped_column(Float)
    ultima_longitud: Mapped[float | None] = mapped_column(Float)
    ultima_ubicacion_en: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    fecha_finalizacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    geometria: Mapped[str | None] = mapped_column(Text)
    tramos: Mapped[str | None] = mapped_column(Text)
    advertencias: Mapped[str | None] = mapped_column(Text)
    proveedor_ruta: Mapped[str | None] = mapped_column(String(40))
    ruta_estimada: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )

    destinos: Mapped[list[RecorridoDireccion]] = relationship(
        "RecorridoDireccion",
        back_populates="recorrido",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

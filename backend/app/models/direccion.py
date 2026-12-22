from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.recorrido_direccion import RecorridoDireccion


class Direccion(TimestampMixin, Base):
    __tablename__ = "direcciones"
    __table_args__ = (
        CheckConstraint(
            "latitud IS NULL OR (latitud >= -90 AND latitud <= 90)",
            name="latitud_valida",
        ),
        CheckConstraint(
            "longitud IS NULL OR (longitud >= -180 AND longitud <= 180)",
            name="longitud_valida",
        ),
        Index("ix_direcciones_nombre", "nombre"),
        Index("ix_direcciones_ciudad", "ciudad"),
        Index("ix_direcciones_activo", "activo"),
        Index("ix_direcciones_direccion_normalizada", "direccion_normalizada"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    direccion_original: Mapped[str] = mapped_column(String(500), nullable=False)
    direccion_normalizada: Mapped[str | None] = mapped_column(String(500))
    ciudad: Mapped[str | None] = mapped_column(String(120))
    departamento: Mapped[str | None] = mapped_column(String(120))
    pais: Mapped[str | None] = mapped_column(String(80))
    latitud: Mapped[float | None] = mapped_column(Float)
    longitud: Mapped[float | None] = mapped_column(Float)
    identificador_geografico: Mapped[str | None] = mapped_column(String(120))
    proveedor_geocodificacion: Mapped[str | None] = mapped_column(String(40))
    hash_dedupe: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    observaciones: Mapped[str | None] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )

    recorridos: Mapped[list[RecorridoDireccion]] = relationship(
        "RecorridoDireccion",
        back_populates="direccion",
    )

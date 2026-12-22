from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class Conjunto(TimestampMixin, Base):
    __tablename__ = "conjuntos"
    __table_args__ = (
        UniqueConstraint(
            "nombre_normalizado",
            "etapa",
            name="uq_conjuntos_nombre_normalizado_etapa",
        ),
        CheckConstraint(
            "latitud IS NULL OR (latitud >= -90 AND latitud <= 90)",
            name="latitud_valida",
        ),
        CheckConstraint(
            "longitud IS NULL OR (longitud >= -180 AND longitud <= 180)",
            name="longitud_valida",
        ),
        Index("ix_conjuntos_nombre_normalizado", "nombre_normalizado"),
        Index("ix_conjuntos_etapa", "etapa"),
        Index("ix_conjuntos_activo", "activo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    nombre_normalizado: Mapped[str] = mapped_column(String(150), nullable=False)
    etapa: Mapped[int] = mapped_column(Integer, nullable=False)
    etapa_nombre: Mapped[str | None] = mapped_column(String(120))
    referencia: Mapped[str | None] = mapped_column(Text)
    latitud: Mapped[float | None] = mapped_column(Float)
    longitud: Mapped[float | None] = mapped_column(Float)
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )

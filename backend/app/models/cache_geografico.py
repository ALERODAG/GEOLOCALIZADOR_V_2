from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, utc_now


class CacheGeografico(Base):
    __tablename__ = "cache_geografico"
    __table_args__ = (
        UniqueConstraint(
            "hash_consulta",
            "proveedor",
            name="consulta_proveedor_unica",
        ),
        CheckConstraint("latitud >= -90 AND latitud <= 90", name="latitud_valida"),
        CheckConstraint(
            "longitud >= -180 AND longitud <= 180",
            name="longitud_valida",
        ),
        Index("ix_cache_geografico_fecha_consulta", "fecha_consulta"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hash_consulta: Mapped[str] = mapped_column(String(64), nullable=False)
    direccion_consultada: Mapped[str] = mapped_column(String(500), nullable=False)
    direccion_normalizada: Mapped[str | None] = mapped_column(String(500))
    latitud: Mapped[float] = mapped_column(Float, nullable=False)
    longitud: Mapped[float] = mapped_column(Float, nullable=False)
    proveedor: Mapped[str] = mapped_column(String(40), nullable=False)
    fecha_consulta: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

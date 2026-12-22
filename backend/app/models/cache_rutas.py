from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, utc_now


class CacheRutas(Base):
    __tablename__ = "cache_rutas"
    __table_args__ = (
        UniqueConstraint("hash_tramo", name="tramo_unico"),
        CheckConstraint(
            "origen_latitud >= -90 AND origen_latitud <= 90",
            name="origen_latitud_valida",
        ),
        CheckConstraint(
            "origen_longitud >= -180 AND origen_longitud <= 180",
            name="origen_longitud_valida",
        ),
        CheckConstraint(
            "destino_latitud >= -90 AND destino_latitud <= 90",
            name="destino_latitud_valida",
        ),
        CheckConstraint(
            "destino_longitud >= -180 AND destino_longitud <= 180",
            name="destino_longitud_valida",
        ),
        CheckConstraint("distancia_metros >= 0", name="distancia_no_negativa"),
        CheckConstraint("duracion_segundos >= 0", name="duracion_no_negativa"),
        Index("ix_cache_rutas_origen", "origen_latitud", "origen_longitud"),
        Index("ix_cache_rutas_destino", "destino_latitud", "destino_longitud"),
        Index("ix_cache_rutas_fecha_actualizacion", "fecha_actualizacion"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    origen_latitud: Mapped[float] = mapped_column(Float, nullable=False)
    origen_longitud: Mapped[float] = mapped_column(Float, nullable=False)
    destino_latitud: Mapped[float] = mapped_column(Float, nullable=False)
    destino_longitud: Mapped[float] = mapped_column(Float, nullable=False)
    distancia_metros: Mapped[int] = mapped_column(Integer, nullable=False)
    duracion_segundos: Mapped[int] = mapped_column(Integer, nullable=False)
    proveedor: Mapped[str] = mapped_column(String(40), nullable=False)
    perfil: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="driving",
        server_default="driving",
    )
    hash_tramo: Mapped[str] = mapped_column(String(64), nullable=False)
    fecha_actualizacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

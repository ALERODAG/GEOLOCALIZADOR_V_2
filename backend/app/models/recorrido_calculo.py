from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    event,
)
from sqlalchemy.schema import DDL
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, utc_now


class RecorridoCalculo(Base):
    """Snapshot inmutable de un cálculo de optimización.

    Nunca se actualiza ni se elimina: una corrección genera otra fila y el
    vínculo se guarda en ``correcciones_calculo``. Así el histórico siempre
    conserva lo que realmente se calculó en su momento.
    """

    __tablename__ = "recorrido_calculos"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('operativo', 'correccion')",
            name="tipo_valido",
        ),
        CheckConstraint("version >= 1", name="version_positiva"),
        CheckConstraint("distancia_total >= 0", name="distancia_no_negativa"),
        CheckConstraint("tiempo_estimado >= 0", name="tiempo_no_negativo"),
        Index("ix_recorrido_calculos_recorrido", "recorrido_id"),
        Index("ix_recorrido_calculos_creado_en", "creado_en"),
        Index("ix_recorrido_calculos_regla_version", "regla_version"),
        Index("ix_recorrido_calculos_tipo", "tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    recorrido_id: Mapped[int | None] = mapped_column(
        ForeignKey("recorridos.id", ondelete="SET NULL"),
        nullable=True,
    )
    recorrido_nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)

    tipo: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="operativo",
        server_default="operativo",
    )
    regla_version: Mapped[str] = mapped_column(String(80), nullable=False)
    regla_config: Mapped[str] = mapped_column(Text, nullable=False)
    algoritmo_version: Mapped[str] = mapped_column(String(20), nullable=False)
    proveedor_matriz: Mapped[str] = mapped_column(String(40), nullable=False)
    perfil: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="driving",
        server_default="driving",
    )
    modalidad: Mapped[str] = mapped_column(String(20), nullable=False)
    volver_origen: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )
    time_limit_segundos: Mapped[int] = mapped_column(Integer, nullable=False)
    max_destinos: Mapped[int] = mapped_column(Integer, nullable=False)
    coordenadas_decimales: Mapped[int] = mapped_column(Integer, nullable=False)

    origen_latitud: Mapped[float] = mapped_column(Float, nullable=False)
    origen_longitud: Mapped[float] = mapped_column(Float, nullable=False)
    destinos_snapshot: Mapped[str] = mapped_column(Text, nullable=False)

    matriz_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    matriz_snapshot: Mapped[str | None] = mapped_column(Text)
    matriz_estimada: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )

    orden_resultante: Mapped[str] = mapped_column(Text, nullable=False)
    distancia_total: Mapped[int] = mapped_column(Integer, nullable=False)
    tiempo_estimado: Mapped[int] = mapped_column(Integer, nullable=False)
    proveedor_ruta: Mapped[str | None] = mapped_column(String(40))
    ruta_estimada: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )
    geometria: Mapped[str | None] = mapped_column(Text)
    tramos: Mapped[str | None] = mapped_column(Text)
    advertencias: Mapped[str | None] = mapped_column(Text)

    hash_insumos: Mapped[str] = mapped_column(String(64), nullable=False)
    hash_resultado: Mapped[str] = mapped_column(String(64), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    creado_por: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="sistema",
        server_default="sistema",
    )


_TRIGGER_INMUTABLE = """
CREATE TRIGGER IF NOT EXISTS trg_recorrido_calculos_no_update
BEFORE UPDATE ON recorrido_calculos
WHEN NOT (OLD.recorrido_id IS NOT NULL AND NEW.recorrido_id IS NULL)
BEGIN
    SELECT RAISE(ABORT, 'recorrido_calculos es inmutable');
END
"""

_TRIGGER_NO_BORRAR = """
CREATE TRIGGER IF NOT EXISTS trg_recorrido_calculos_no_delete
BEFORE DELETE ON recorrido_calculos
BEGIN
    SELECT RAISE(ABORT, 'recorrido_calculos es inmutable');
END
"""

for _ddl in (_TRIGGER_INMUTABLE, _TRIGGER_NO_BORRAR):
    event.listen(
        RecorridoCalculo.__table__,
        "after_create",
        DDL(_ddl).execute_if(dialect="sqlite"),
    )

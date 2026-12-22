from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    event,
)
from sqlalchemy.schema import DDL
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, utc_now


class CorreccionEvento(Base):
    """Bitácora append-only de las transiciones de una corrección.

    Cada evento encadena el hash del evento anterior para detectar
    alteraciones posteriores.
    """

    __tablename__ = "correccion_eventos"
    __table_args__ = (
        Index("ix_correccion_eventos_correccion", "correccion_id"),
        Index("ix_correccion_eventos_creado_en", "creado_en"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    correccion_id: Mapped[int] = mapped_column(
        ForeignKey("correcciones_calculo.id", ondelete="RESTRICT"),
        nullable=False,
    )
    accion: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    detalle: Mapped[str | None] = mapped_column(Text)
    hash_anterior: Mapped[str | None] = mapped_column(String(64))
    hash_evento: Mapped[str] = mapped_column(String(64), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


_TRIGGER_INMUTABLE = """
CREATE TRIGGER IF NOT EXISTS trg_{table}_no_update
BEFORE UPDATE ON {table}
BEGIN
    SELECT RAISE(ABORT, '{table} es inmutable');
END
"""

_TRIGGER_NO_BORRAR = """
CREATE TRIGGER IF NOT EXISTS trg_{table}_no_delete
BEFORE DELETE ON {table}
BEGIN
    SELECT RAISE(ABORT, '{table} es inmutable');
END
"""

for _table in (CorreccionEvento.__table__,):
    for _ddl in (_TRIGGER_INMUTABLE, _TRIGGER_NO_BORRAR):
        event.listen(
            _table,
            "after_create",
            DDL(_ddl.format(table=_table.name)).execute_if(dialect="sqlite"),
        )

"""historico y correcciones

Revision ID: b8e1c2d3f4a5
Revises: fcd32e53873a
Create Date: 2026-12-22 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b8e1c2d3f4a5'
down_revision: Union[str, None] = 'b7c1d2e3f4a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'recorrido_calculos',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('recorrido_id', sa.Integer(), nullable=True),
        sa.Column('recorrido_nombre', sa.String(length=150), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=20), server_default='operativo', nullable=False),
        sa.Column('regla_version', sa.String(length=80), nullable=False),
        sa.Column('regla_config', sa.Text(), nullable=False),
        sa.Column('algoritmo_version', sa.String(length=20), nullable=False),
        sa.Column('proveedor_matriz', sa.String(length=40), nullable=False),
        sa.Column('perfil', sa.String(length=20), server_default='driving', nullable=False),
        sa.Column('modalidad', sa.String(length=20), nullable=False),
        sa.Column('volver_origen', sa.Boolean(), server_default='0', nullable=False),
        sa.Column('time_limit_segundos', sa.Integer(), nullable=False),
        sa.Column('max_destinos', sa.Integer(), nullable=False),
        sa.Column('coordenadas_decimales', sa.Integer(), nullable=False),
        sa.Column('origen_latitud', sa.Float(), nullable=False),
        sa.Column('origen_longitud', sa.Float(), nullable=False),
        sa.Column('destinos_snapshot', sa.Text(), nullable=False),
        sa.Column('matriz_hash', sa.String(length=64), nullable=False),
        sa.Column('matriz_snapshot', sa.Text(), nullable=True),
        sa.Column('matriz_estimada', sa.Boolean(), server_default='0', nullable=False),
        sa.Column('orden_resultante', sa.Text(), nullable=False),
        sa.Column('distancia_total', sa.Integer(), nullable=False),
        sa.Column('tiempo_estimado', sa.Integer(), nullable=False),
        sa.Column('proveedor_ruta', sa.String(length=40), nullable=True),
        sa.Column('ruta_estimada', sa.Boolean(), server_default='0', nullable=False),
        sa.Column('geometria', sa.Text(), nullable=True),
        sa.Column('tramos', sa.Text(), nullable=True),
        sa.Column('advertencias', sa.Text(), nullable=True),
        sa.Column('hash_insumos', sa.String(length=64), nullable=False),
        sa.Column('hash_resultado', sa.String(length=64), nullable=False),
        sa.Column('creado_en', sa.DateTime(timezone=True), nullable=False),
        sa.Column('creado_por', sa.String(length=100), server_default='sistema', nullable=False),
        sa.CheckConstraint("tipo IN ('operativo', 'correccion')", name=op.f('ck_recorrido_calculos_tipo_valido')),
        sa.CheckConstraint('version >= 1', name=op.f('ck_recorrido_calculos_version_positiva')),
        sa.CheckConstraint('distancia_total >= 0', name=op.f('ck_recorrido_calculos_distancia_no_negativa')),
        sa.CheckConstraint('tiempo_estimado >= 0', name=op.f('ck_recorrido_calculos_tiempo_no_negativo')),
        sa.ForeignKeyConstraint(['recorrido_id'], ['recorridos.id'], name=op.f('fk_recorrido_calculos_recorrido_id_recorridos'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_recorrido_calculos')),
    )
    with op.batch_alter_table('recorrido_calculos', schema=None) as batch_op:
        batch_op.create_index('ix_recorrido_calculos_creado_en', ['creado_en'], unique=False)
        batch_op.create_index('ix_recorrido_calculos_recorrido', ['recorrido_id'], unique=False)
        batch_op.create_index('ix_recorrido_calculos_regla_version', ['regla_version'], unique=False)
        batch_op.create_index('ix_recorrido_calculos_tipo', ['tipo'], unique=False)

    op.create_table(
        'correcciones_calculo',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('recorrido_id', sa.Integer(), nullable=True),
        sa.Column('calculo_original_id', sa.Integer(), nullable=False),
        sa.Column('calculo_corregido_id', sa.Integer(), nullable=True),
        sa.Column('estado', sa.String(length=20), server_default='propuesta', nullable=False),
        sa.Column('motivo', sa.Text(), nullable=False),
        sa.Column('observaciones', sa.Text(), nullable=True),
        sa.Column('regla_original', sa.Text(), nullable=False),
        sa.Column('regla_corregida', sa.Text(), nullable=False),
        sa.Column('diff', sa.Text(), nullable=False),
        sa.Column('solicitado_por', sa.String(length=100), nullable=False),
        sa.Column('aprobado_por', sa.String(length=100), nullable=True),
        sa.Column('aplicado_por', sa.String(length=100), nullable=True),
        sa.Column('revertido_por', sa.String(length=100), nullable=True),
        sa.Column('fecha_solicitud', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fecha_aprobacion', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_aplicacion', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_reversion', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("estado IN ('propuesta', 'aprobada', 'aplicada', 'rechazada', 'revertida')", name=op.f('ck_correcciones_calculo_estado_valido')),
        sa.ForeignKeyConstraint(['calculo_corregido_id'], ['recorrido_calculos.id'], name=op.f('fk_correcciones_calculo_calculo_corregido_id_recorrido_calculos'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['calculo_original_id'], ['recorrido_calculos.id'], name=op.f('fk_correcciones_calculo_calculo_original_id_recorrido_calculos'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['recorrido_id'], ['recorridos.id'], name=op.f('fk_correcciones_calculo_recorrido_id_recorridos'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_correcciones_calculo')),
    )
    with op.batch_alter_table('correcciones_calculo', schema=None) as batch_op:
        batch_op.create_index('ix_correcciones_calculo_estado', ['estado'], unique=False)
        batch_op.create_index('ix_correcciones_calculo_original', ['calculo_original_id'], unique=False)
        batch_op.create_index('ix_correcciones_calculo_recorrido', ['recorrido_id'], unique=False)

    op.create_table(
        'correccion_eventos',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('correccion_id', sa.Integer(), nullable=False),
        sa.Column('accion', sa.String(length=30), nullable=False),
        sa.Column('actor', sa.String(length=100), nullable=False),
        sa.Column('detalle', sa.Text(), nullable=True),
        sa.Column('hash_anterior', sa.String(length=64), nullable=True),
        sa.Column('hash_evento', sa.String(length=64), nullable=False),
        sa.Column('creado_en', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['correccion_id'], ['correcciones_calculo.id'], name=op.f('fk_correccion_eventos_correccion_id_correcciones_calculo'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_correccion_eventos')),
    )
    with op.batch_alter_table('correccion_eventos', schema=None) as batch_op:
        batch_op.create_index('ix_correccion_eventos_correccion', ['correccion_id'], unique=False)
        batch_op.create_index('ix_correccion_eventos_creado_en', ['creado_en'], unique=False)

    op.execute(
        "CREATE TRIGGER IF NOT EXISTS trg_recorrido_calculos_no_update "
        "BEFORE UPDATE ON recorrido_calculos "
        "WHEN NOT (OLD.recorrido_id IS NOT NULL AND NEW.recorrido_id IS NULL) "
        "BEGIN SELECT RAISE(ABORT, 'recorrido_calculos es inmutable'); END"
    )
    for tabla in ('recorrido_calculos', 'correccion_eventos'):
        op.execute(
            f"CREATE TRIGGER IF NOT EXISTS trg_{tabla}_no_delete "
            f"BEFORE DELETE ON {tabla} "
            f"BEGIN SELECT RAISE(ABORT, '{tabla} es inmutable'); END"
        )
    op.execute(
        "CREATE TRIGGER IF NOT EXISTS trg_correccion_eventos_no_update "
        "BEFORE UPDATE ON correccion_eventos "
        "BEGIN SELECT RAISE(ABORT, 'correccion_eventos es inmutable'); END"
    )


def downgrade() -> None:
    for tabla in ('recorrido_calculos', 'correccion_eventos'):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tabla}_no_update")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tabla}_no_delete")

    with op.batch_alter_table('correccion_eventos', schema=None) as batch_op:
        batch_op.drop_index('ix_correccion_eventos_creado_en')
        batch_op.drop_index('ix_correccion_eventos_correccion')
    op.drop_table('correccion_eventos')

    with op.batch_alter_table('correcciones_calculo', schema=None) as batch_op:
        batch_op.drop_index('ix_correcciones_calculo_recorrido')
        batch_op.drop_index('ix_correcciones_calculo_original')
        batch_op.drop_index('ix_correcciones_calculo_estado')
    op.drop_table('correcciones_calculo')

    with op.batch_alter_table('recorrido_calculos', schema=None) as batch_op:
        batch_op.drop_index('ix_recorrido_calculos_tipo')
        batch_op.drop_index('ix_recorrido_calculos_regla_version')
        batch_op.drop_index('ix_recorrido_calculos_recorrido')
        batch_op.drop_index('ix_recorrido_calculos_creado_en')
    op.drop_table('recorrido_calculos')

"""catalogo de conjuntos

Revision ID: b7c1d2e3f4a5
Revises: fcd32e53873a
Create Date: 2026-12-14 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7c1d2e3f4a5'
down_revision: Union[str, None] = 'fcd32e53873a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'conjuntos',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('nombre', sa.String(length=150), nullable=False),
        sa.Column('nombre_normalizado', sa.String(length=150), nullable=False),
        sa.Column('etapa', sa.Integer(), nullable=False),
        sa.Column('etapa_nombre', sa.String(length=120), nullable=True),
        sa.Column('referencia', sa.Text(), nullable=True),
        sa.Column('latitud', sa.Float(), nullable=True),
        sa.Column('longitud', sa.Float(), nullable=True),
        sa.Column('activo', sa.Boolean(), server_default='1', nullable=False),
        sa.Column('fecha_creacion', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fecha_actualizacion', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            'latitud IS NULL OR (latitud >= -90 AND latitud <= 90)',
            name='ck_conjuntos_latitud_valida',
        ),
        sa.CheckConstraint(
            'longitud IS NULL OR (longitud >= -180 AND longitud <= 180)',
            name='ck_conjuntos_longitud_valida',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'nombre_normalizado',
            'etapa',
            name='uq_conjuntos_nombre_normalizado_etapa',
        ),
    )
    op.create_index(
        'ix_conjuntos_nombre_normalizado',
        'conjuntos',
        ['nombre_normalizado'],
        unique=False,
    )
    op.create_index('ix_conjuntos_etapa', 'conjuntos', ['etapa'], unique=False)
    op.create_index('ix_conjuntos_activo', 'conjuntos', ['activo'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_conjuntos_activo', table_name='conjuntos')
    op.drop_index('ix_conjuntos_etapa', table_name='conjuntos')
    op.drop_index('ix_conjuntos_nombre_normalizado', table_name='conjuntos')
    op.drop_table('conjuntos')

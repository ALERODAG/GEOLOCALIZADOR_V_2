from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

from app.core.config import get_settings
from app.utils.text import (
    coincide_busqueda,
    normalize_text,
    variantes_numericas,
)

ARCHIVO_POR_DEFECTO = Path(
    r"D:\DESARROLLO_DE_SOFTWARE\app_navegacion\consjuntos.xlsx"
)
RE_ETAPA = re.compile(r"^Etapa\s+(\d+)\s*(?:\((.*?)\))?", re.IGNORECASE)
RE_COORDENADAS = re.compile(
    r"^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$"
)
CORRECCIONES_COORDENADAS: dict[
    str,
    tuple[tuple[float, float], tuple[float, float]],
] = {
    "caobo": (
        (4.600592008979107, -74.21388204906259),
        (4.599833, -74.214684),
    ),
}


def leer_conjuntos(archivo: Path) -> list[dict]:
    wb = load_workbook(archivo, read_only=True, data_only=True)
    try:
        ws = wb.active
        if ws is None:
            return []

        etapa = None
        etapa_nombre = None
        conjuntos: list[dict] = []

        for fila in ws.iter_rows(values_only=True):
            valores = [
                str(valor).strip() if valor is not None else ""
                for valor in fila
            ]
            nombre = valores[0] if valores else ""
            if not nombre:
                continue

            coincidencia = RE_ETAPA.match(nombre)
            if coincidencia:
                etapa = int(coincidencia.group(1))
                etapa_nombre = (coincidencia.group(2) or "").strip() or None
                continue

            if etapa is None:
                continue

            latitud = longitud = None
            referencias: list[str] = []
            for valor in valores[1:]:
                if not valor:
                    continue
                coord = RE_COORDENADAS.match(valor)
                if coord:
                    latitud = float(coord.group(1))
                    longitud = float(coord.group(2))
                else:
                    referencias.append(valor)

            nombre_normalizado = normalize_text(nombre)
            correccion = CORRECCIONES_COORDENADAS.get(nombre_normalizado)
            if (
                correccion is not None
                and latitud is not None
                and longitud is not None
                and abs(latitud - correccion[0][0]) < 1e-7
                and abs(longitud - correccion[0][1]) < 1e-7
            ):
                latitud, longitud = correccion[1]

            conjuntos.append(
                {
                    "nombre": nombre,
                    "nombre_normalizado": nombre_normalizado,
                    "etapa": etapa,
                    "etapa_nombre": etapa_nombre,
                    "referencia": "; ".join(referencias) or None,
                    "latitud": latitud,
                    "longitud": longitud,
                }
            )

        return conjuntos
    finally:
        wb.close()


def _coincide_aproximado(
    nombre_normalizado: str,
    consulta: str,
    umbral: float = 0.82,
) -> bool:
    tokens_nombre = nombre_normalizado.split()
    if not tokens_nombre:
        return False
    for variante in variantes_numericas(consulta):
        tokens_consulta = variante.split()
        if not tokens_consulta:
            continue
        if all(
            token in tokens_nombre
            or any(
                SequenceMatcher(None, token, candidato).ratio() >= umbral
                for candidato in tokens_nombre
            )
            for token in tokens_consulta
        ):
            return True
    return False


def id_estable(nombre_normalizado: str, etapa: int) -> int:
    digest = hashlib.sha1(
        f"{nombre_normalizado}|{etapa}".encode("utf-8")
    ).digest()
    return (int.from_bytes(digest[:4], "big") & 0x7FFFFFFF) or 1


@dataclass(frozen=True)
class ConjuntoCatalogoItem:
    id: int
    nombre: str
    nombre_normalizado: str
    etapa: int
    etapa_nombre: str | None
    referencia: str | None
    latitud: float | None
    longitud: float | None
    activo: bool
    fecha_creacion: datetime
    fecha_actualizacion: datetime
    origen: str = "catalogo"
    confianza: float | None = None


class ConjuntoCatalogoExcel:
    def __init__(self, archivo: str | Path = ARCHIVO_POR_DEFECTO) -> None:
        self.archivo = Path(archivo)
        self._lock = threading.Lock()
        self._mtime: float | None = None
        self._items: list[ConjuntoCatalogoItem] = []

    @property
    def disponible(self) -> bool:
        return self.archivo.is_file()

    def _cargar(self) -> None:
        if not self.disponible:
            self._items = []
            self._mtime = None
            return

        try:
            mtime = self.archivo.stat().st_mtime
        except OSError:
            self._items = []
            self._mtime = None
            return

        if self._mtime == mtime:
            return

        with self._lock:
            try:
                mtime = self.archivo.stat().st_mtime
            except OSError:
                self._items = []
                self._mtime = None
                return
            if self._mtime == mtime:
                return

            fecha = datetime.fromtimestamp(mtime)
            self._items = [
                ConjuntoCatalogoItem(
                    id=id_estable(
                        registro["nombre_normalizado"],
                        registro["etapa"],
                    ),
                    nombre=registro["nombre"],
                    nombre_normalizado=registro["nombre_normalizado"],
                    etapa=registro["etapa"],
                    etapa_nombre=registro["etapa_nombre"],
                    referencia=registro["referencia"],
                    latitud=registro["latitud"],
                    longitud=registro["longitud"],
                    activo=True,
                    fecha_creacion=fecha,
                    fecha_actualizacion=fecha,
                )
                for registro in leer_conjuntos(self.archivo)
            ]
            self._mtime = mtime

    def buscar(
        self,
        *,
        q: str | None = None,
        etapa: int | None = None,
        limit: int = 20,
    ) -> tuple[list[ConjuntoCatalogoItem], int]:
        self._cargar()
        normalizado = normalize_text(q) if q else ""

        por_etapa = [
            item
            for item in self._items
            if etapa is None or item.etapa == etapa
        ]
        filtrados = por_etapa
        if normalizado:
            filtrados = [
                item
                for item in por_etapa
                if coincide_busqueda(item.nombre_normalizado, normalizado)
                or (
                    item.referencia
                    and coincide_busqueda(
                        normalize_text(item.referencia),
                        normalizado,
                    )
                )
            ]
            if not filtrados:
                filtrados = [
                    item
                    for item in por_etapa
                    if _coincide_aproximado(
                        item.nombre_normalizado,
                        normalizado,
                    )
                ]

        variantes = variantes_numericas(normalizado) if normalizado else []
        filtrados.sort(
            key=lambda item: (
                0
                if any(
                    item.nombre_normalizado.startswith(variante)
                    for variante in variantes
                )
                else 1,
                item.etapa,
                item.nombre.lower(),
            )
        )
        return filtrados[:limit], len(filtrados)

    def get_by_nombre(
        self,
        nombre_normalizado: str,
    ) -> ConjuntoCatalogoItem | None:
        self._cargar()
        for item in sorted(self._items, key=lambda registro: registro.etapa):
            if item.nombre_normalizado == nombre_normalizado:
                return item
        return None


@lru_cache
def get_catalogo_excel() -> ConjuntoCatalogoExcel | None:
    settings = get_settings()
    if settings.conjuntos_source.lower() != "excel":
        return None
    return ConjuntoCatalogoExcel(settings.conjuntos_excel_path)

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.conjunto import Conjunto
from app.models.direccion import Direccion
from app.repositories.conjunto_repository import ConjuntoRepository
from app.repositories.direccion_repository import DireccionRepository
from app.schemas.direccion import DireccionCreate, DireccionUpdate
from app.services.conjunto_catalogo import (
    ConjuntoCatalogoExcel,
    ConjuntoCatalogoItem,
)
from app.services.geocoding_service import GeocodingService
from app.services.ia_conjuntos_service import IAConjuntosService
from app.utils.text import make_hash, normalize_text

logger = logging.getLogger(__name__)

_LUGARES_NO_RESIDENCIALES = (
    "centro comercial",
    "mall",
    "hospital",
    "clinica",
    "universidad",
    "colegio",
    "parque",
    "estadio",
    "banco",
    "supermercado",
    "almacen",
    "restaurante",
    "hotel",
    "aeropuerto",
    "terminal",
    "iglesia",
    "plaza",
    "estacion",
)


class AddressService:
    def __init__(
        self,
        repository: DireccionRepository | None = None,
        geocoding_service: GeocodingService | None = None,
        conjunto_repository: ConjuntoRepository | None = None,
        conjunto_catalogo: ConjuntoCatalogoExcel | None = None,
        ia_conjuntos: IAConjuntosService | None = None,
    ) -> None:
        self.repository = repository or DireccionRepository()
        self.conjunto_repository = conjunto_repository or ConjuntoRepository()
        self.conjunto_catalogo = conjunto_catalogo
        self.ia_conjuntos = ia_conjuntos
        if geocoding_service is None:
            raise ValueError("AddressService requiere un servicio de geocodificación.")
        self.geocoding = geocoding_service

    @staticmethod
    def _hash(direccion: str, ciudad: str | None, pais: str | None) -> str:
        return make_hash(direccion, ciudad or "", pais or "")

    @staticmethod
    def _nombre_conjunto(direccion: str) -> str:
        normalizado = normalize_text(direccion)
        for prefijo in ("conjunto residencial ", "conjunto "):
            if normalizado.startswith(prefijo):
                normalizado = normalizado[len(prefijo) :]
                break
        return normalizado.split(",")[0].strip()

    async def _buscar_conjunto(
        self,
        session: AsyncSession,
        direccion: str,
    ) -> Conjunto | ConjuntoCatalogoItem | None:
        nombre = self._nombre_conjunto(direccion)
        if not nombre:
            return None
        if self.conjunto_catalogo is not None and self.conjunto_catalogo.disponible:
            item = self.conjunto_catalogo.get_by_nombre(nombre)
        else:
            item = await self.conjunto_repository.get_by_nombre(session, nombre)
        if item is not None:
            return item
        if (
            self.ia_conjuntos is not None
            and self.ia_conjuntos.habilitado
            and not self._es_lugar_no_residencial(nombre)
        ):
            return await self.ia_conjuntos.resolver_con_coordenadas(nombre)
        return None

    @staticmethod
    def _es_lugar_no_residencial(nombre: str) -> bool:
        return any(
            palabra in nombre for palabra in _LUGARES_NO_RESIDENCIALES
        )

    @staticmethod
    def _aplicar_conjunto(
        direccion: Direccion,
        conjunto: Conjunto | ConjuntoCatalogoItem,
    ) -> None:
        direccion.latitud = conjunto.latitud
        direccion.longitud = conjunto.longitud
        direccion.direccion_normalizada = (
            f"Conjunto {conjunto.nombre}, Ciudad Verde, Soacha, Cundinamarca"
        )
        direccion.proveedor_geocodificacion = getattr(
            conjunto, "origen", "catalogo"
        )
        direccion.identificador_geografico = f"conjunto:{conjunto.id}"
        direccion.ciudad = direccion.ciudad or "Soacha"
        direccion.departamento = direccion.departamento or "Cundinamarca"
        direccion.pais = direccion.pais or "Colombia"


    async def listar(
        self,
        session: AsyncSession,
        *,
        page: int = 1,
        limit: int = 50,
        q: str | None = None,
        activo: bool | None = True,
    ) -> tuple[list[Direccion], int]:
        return await self.repository.list(
            session,
            page=page,
            limit=limit,
            q=q,
            activo=activo,
        )

    async def obtener(self, session: AsyncSession, direccion_id: int) -> Direccion:
        direccion = await self.repository.get(session, direccion_id)
        if direccion is None:
            raise AppError(404, "DIRECCION_NO_ENCONTRADA", "La dirección no existe.")
        return direccion

    async def crear(
        self,
        session: AsyncSession,
        data: DireccionCreate,
    ) -> Direccion:
        hash_dedupe = self._hash(
            data.direccion_original,
            data.ciudad,
            data.pais,
        )
        conjunto = None
        if data.latitud is None or data.longitud is None:
            conjunto = await self._buscar_conjunto(
                session,
                data.direccion_original,
            )
        existente = await self.repository.get_by_hash(session, hash_dedupe)

        if existente is not None:
            tiene_coordenadas_catalogo = (
                conjunto is not None
                and conjunto.latitud is not None
                and conjunto.longitud is not None
            )
            if existente.activo:
                if (
                    tiene_coordenadas_catalogo
                    and existente.proveedor_geocodificacion != "manual"
                    and (
                        existente.latitud != conjunto.latitud
                        or existente.longitud != conjunto.longitud
                    )
                ):
                    self._aplicar_conjunto(existente, conjunto)
                    await session.commit()
                    await session.refresh(existente)
                return existente
            existente.activo = True
            existente.nombre = data.nombre
            existente.observaciones = data.observaciones
            if tiene_coordenadas_catalogo:
                self._aplicar_conjunto(existente, conjunto)
            await session.commit()
            await session.refresh(existente)
            return existente

        latitud = data.latitud
        longitud = data.longitud
        direccion_normalizada = data.direccion_original
        proveedor = "manual"
        identificador = None
        ciudad = data.ciudad
        departamento = data.departamento
        pais = data.pais

        if (latitud is None or longitud is None) and conjunto is not None:
            direccion_normalizada = (
                f"Conjunto {conjunto.nombre}, Ciudad Verde, Soacha, Cundinamarca"
            )
            identificador = f"conjunto:{conjunto.id}"
            ciudad = ciudad or "Soacha"
            departamento = departamento or "Cundinamarca"
            pais = pais or "Colombia"
            if conjunto.latitud is not None and conjunto.longitud is not None:
                latitud = conjunto.latitud
                longitud = conjunto.longitud
                proveedor = getattr(conjunto, "origen", "catalogo")
            else:
                proveedor = "catalogo_sin_coordenadas"
        elif latitud is None or longitud is None:
            result = await self.geocoding.geocodificar(
                session,
                direccion=data.direccion_original,
                ciudad=data.ciudad or ("Soacha" if conjunto else None),
                pais=data.pais,
            )
            latitud = result.latitud
            longitud = result.longitud
            direccion_normalizada = result.direccion_normalizada
            proveedor = result.proveedor
            identificador = result.identificador
            ciudad = ciudad or result.ciudad
            departamento = departamento or result.departamento
            pais = pais or result.pais


        direccion = Direccion(
            nombre=data.nombre,
            direccion_original=data.direccion_original,
            direccion_normalizada=direccion_normalizada,
            ciudad=ciudad,
            departamento=departamento,
            pais=pais,
            latitud=latitud,
            longitud=longitud,
            identificador_geografico=identificador,
            proveedor_geocodificacion=proveedor,
            hash_dedupe=hash_dedupe,
            observaciones=data.observaciones,
            activo=True,
        )
        await self.repository.add(session, direccion)
        await session.commit()
        await session.refresh(direccion)
        return direccion

    async def actualizar(
        self,
        session: AsyncSession,
        direccion_id: int,
        data: DireccionUpdate,
    ) -> Direccion:
        direccion = await self.obtener(session, direccion_id)
        cambios = data.model_dump(exclude_unset=True)

        nueva_direccion = cambios.get("direccion_original", direccion.direccion_original)
        nueva_ciudad = cambios.get("ciudad", direccion.ciudad)
        nuevo_pais = cambios.get("pais", direccion.pais)
        nuevo_hash = self._hash(nueva_direccion, nueva_ciudad, nuevo_pais)

        if nuevo_hash != direccion.hash_dedupe:
            conflicto = await self.repository.get_by_hash(session, nuevo_hash)
            if conflicto is not None and conflicto.id != direccion.id:
                raise AppError(
                    409,
                    "DIRECCION_DUPLICADA",
                    "Ya existe una dirección equivalente.",
                    [conflicto.id],
                )

        direccion_cambio = any(
            campo in cambios and cambios[campo] != getattr(direccion, campo)
            for campo in ("direccion_original", "ciudad", "pais")
        )
        coordenadas_manuales = data.latitud is not None and data.longitud is not None

        for campo, valor in cambios.items():
            setattr(direccion, campo, valor)

        if coordenadas_manuales:
            direccion.direccion_normalizada = direccion.direccion_original
            direccion.proveedor_geocodificacion = "manual"
            direccion.identificador_geografico = None
        elif direccion_cambio:
            result = await self.geocoding.geocodificar(
                session,
                direccion=direccion.direccion_original,
                ciudad=direccion.ciudad,
                pais=direccion.pais,
            )
            direccion.latitud = result.latitud
            direccion.longitud = result.longitud
            direccion.direccion_normalizada = result.direccion_normalizada
            direccion.proveedor_geocodificacion = result.proveedor
            direccion.identificador_geografico = result.identificador
            direccion.ciudad = direccion.ciudad or result.ciudad
            direccion.departamento = direccion.departamento or result.departamento
            direccion.pais = direccion.pais or result.pais

        direccion.hash_dedupe = nuevo_hash
        await session.commit()
        await session.refresh(direccion)
        return direccion

    async def eliminar(self, session: AsyncSession, direccion_id: int) -> None:
        direccion = await self.obtener(session, direccion_id)
        await self.repository.quitar_de_recorridos(session, direccion.id)
        direccion.activo = False
        await session.commit()

    async def limpiar(self, session: AsyncSession) -> int:
        stmt = select(Direccion).where(Direccion.activo.is_(True))
        direcciones = list((await session.execute(stmt)).scalars().all())
        for direccion in direcciones:
            await self.repository.quitar_de_recorridos(session, direccion.id)
            direccion.activo = False
        await session.commit()
        return len(direcciones)

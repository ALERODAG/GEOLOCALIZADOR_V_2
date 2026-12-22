from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.providers.base import (
    AddressSugerida,
    ConjuntoSugerido,
    ProviderError,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://generativelanguage.googleapis.com"

_INSTRUCCIONES_GEOCODIFICACION = """Eres un localizador experto de direcciones y lugares en Bogotá y Soacha (Ciudad Verde), Cundinamarca, Colombia.
El geocodificador principal no encontró la consulta. Identifica la dirección, conjunto residencial, centro comercial, parque, hospital, universidad u otro lugar de interés más probable, solo si lo reconoces con seguridad.
Responde SOLO con JSON válido con esta forma:
{{"direccion_normalizada":"...","latitud":4.6,"longitud":-74.1,"confianza":0.8}}
Reglas:
- No inventes coordenadas: usa null en latitud y longitud si no estás seguro.
- direccion_normalizada debe ser el nombre oficial del lugar seguido de su dirección completa, con ciudad y país cuando los conozcas.
- Si reconoces el lugar pero no las coordenadas, deja latitud y longitud en null y completa direccion_normalizada.
- confianza entre 0 y 1.
Consulta: {direccion}
Ciudad: {ciudad}
País: {pais}"""

_INSTRUCCIONES = """Eres un asistente experto en direcciones y conjuntos residenciales de Ciudad Verde, Soacha, Cundinamarca, Colombia.
El catálogo local (Excel) no contiene la consulta del usuario. Devuelve hasta {limite} coincidencias reales de conjuntos de Ciudad Verde.
Responde SOLO con JSON válido con esta forma:
{{"items":[{{"nombre":"...","etapa":1,"etapa_nombre":"...","referencia":"...","latitud":4.6,"longitud":-74.1,"confianza":0.8}}]}}
Reglas:
- Solo devuelve conjuntos residenciales. Si la consulta es un centro comercial, parque, hospital, universidad, vía u otro tipo de lugar, responde {{"items":[]}}.
- No inventes coordenadas: usa null si no estás seguro.
- etapa puede ser null si no la conoces.
- confianza entre 0 y 1.
- Si no hay coincidencia, responde {{"items":[]}}.
Consulta del usuario: {consulta}"""


def _extraer_json(texto: str) -> Any:
    limpio = texto.strip()
    if limpio.startswith("```"):
        limpio = limpio.strip("`").strip()
        if limpio.lower().startswith("json"):
            limpio = limpio[4:].strip()
    try:
        return json.loads(limpio)
    except (TypeError, ValueError):
        inicio = limpio.find("{")
        fin = limpio.rfind("}")
        if inicio >= 0 and fin > inicio:
            try:
                return json.loads(limpio[inicio : fin + 1])
            except ValueError:
                return {}
    return {}


def _texto_candidato(data: dict) -> str:
    candidatos = data.get("candidates") or []
    if not candidatos:
        return ""
    partes = (candidatos[0].get("content") or {}).get("parts") or []
    return "".join(
        parte.get("text", "")
        for parte in partes
        if isinstance(parte, dict) and not parte.get("thought")
    )


def _float_opcional(valor: Any, minimo: float, maximo: float) -> float | None:
    if valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if numero < minimo or numero > maximo:
        return None
    return numero


def _entero_opcional(valor: Any, minimo: int, maximo: int) -> int | None:
    if valor is None:
        return None
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None
    if numero < minimo or numero > maximo:
        return None
    return numero


def _texto_opcional(valor: Any) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


class GeminiCatalogProvider:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_segundos: float = 20.0,
    ) -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY es obligatoria para usar Gemini.")
        self._api_key = api_key.strip()
        self._model = model
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=httpx.Timeout(timeout_segundos),
        )

    async def _generar(self, prompt: str) -> dict:
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        try:
            response = await self._client.post(
                f"/v1beta/models/{self._model}:generateContent",
                headers={"x-goog-api-key": self._api_key},
                json=payload,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Gemini: %s", exc)
            raise ProviderError("No fue posible consultar Gemini.") from exc
        return response.json()

    async def buscar_conjuntos(
        self,
        consulta: str,
        limite: int = 8,
    ) -> list[ConjuntoSugerido]:
        prompt = _INSTRUCCIONES.format(consulta=consulta, limite=limite)
        data = await self._generar(prompt)
        crudo = _extraer_json(_texto_candidato(data))
        if isinstance(crudo, dict):
            items = crudo.get("items") or []
        elif isinstance(crudo, list):
            items = crudo
        else:
            items = []

        sugerencias: list[ConjuntoSugerido] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            nombre = _texto_opcional(item.get("nombre"))
            if not nombre:
                continue
            confianza = _float_opcional(item.get("confianza"), 0.0, 1.0) or 0.0
            sugerencias.append(
                ConjuntoSugerido(
                    nombre=nombre,
                    etapa=_entero_opcional(item.get("etapa"), 1, 99),
                    etapa_nombre=_texto_opcional(item.get("etapa_nombre")),
                    referencia=_texto_opcional(item.get("referencia")),
                    latitud=_float_opcional(item.get("latitud"), -90.0, 90.0),
                    longitud=_float_opcional(item.get("longitud"), -180.0, 180.0),
                    confianza=confianza,
                )
            )
            if len(sugerencias) >= limite:
                break
        return sugerencias

    async def geocodificar_direccion(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> AddressSugerida | None:
        if not direccion.strip():
            return None
        prompt = _INSTRUCCIONES_GEOCODIFICACION.format(
            direccion=direccion,
            ciudad=ciudad or "no indicada",
            pais=pais or "Colombia",
        )
        data = await self._generar(prompt)
        crudo = _extraer_json(_texto_candidato(data))
        if not isinstance(crudo, dict):
            return None

        return AddressSugerida(
            direccion_normalizada=(
                _texto_opcional(crudo.get("direccion_normalizada")) or direccion
            ),
            latitud=_float_opcional(crudo.get("latitud"), -90.0, 90.0),
            longitud=_float_opcional(crudo.get("longitud"), -180.0, 180.0),
            confianza=_float_opcional(crudo.get("confianza"), 0.0, 1.0) or 0.0,
        )

    async def aclose(self) -> None:
        await self._client.aclose()


def build_gemini_catalog_provider() -> GeminiCatalogProvider:
    settings = get_settings()
    return GeminiCatalogProvider(
        settings.gemini_api_key,
        settings.gemini_model,
        timeout_segundos=float(settings.gemini_timeout_seconds),
    )

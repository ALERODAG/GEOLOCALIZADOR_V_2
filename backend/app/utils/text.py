import hashlib
import re
import unicodedata


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"\s+", " ", value).strip().lower()
    return value


_PALABRAS_NUMERO = {
    "uno": 1,
    "primero": 1,
    "primera": 1,
    "dos": 2,
    "segundo": 2,
    "segunda": 2,
    "tres": 3,
    "tercero": 3,
    "tercera": 3,
    "cuatro": 4,
    "cuarto": 4,
    "cuarta": 4,
    "cinco": 5,
    "quinto": 5,
    "quinta": 5,
    "seis": 6,
    "sexto": 6,
    "sexta": 6,
    "siete": 7,
    "septimo": 7,
    "septima": 7,
    "ocho": 8,
    "octavo": 8,
    "octava": 8,
    "nueve": 9,
    "noveno": 9,
    "novena": 9,
    "diez": 10,
    "decimo": 10,
    "decima": 10,
}

_ROMANOS = {
    1: "i",
    2: "ii",
    3: "iii",
    4: "iv",
    5: "v",
    6: "vi",
    7: "vii",
    8: "viii",
    9: "ix",
    10: "x",
}

_NUMERO_PALABRA = {
    1: "uno",
    2: "dos",
    3: "tres",
    4: "cuatro",
    5: "cinco",
    6: "seis",
    7: "siete",
    8: "ocho",
    9: "nueve",
    10: "diez",
}


def _numero_de_token(token: str) -> int | None:
    if token.isdigit():
        numero = int(token)
        return numero if numero in _ROMANOS else None
    if token in _PALABRAS_NUMERO:
        return _PALABRAS_NUMERO[token]
    for numero, romano in _ROMANOS.items():
        if token == romano:
            return numero
    return None


def patrones_busqueda(texto: str) -> list[str]:
    """Patrones que respetan límites de palabra para evitar coincidencias parciales."""

    return [texto, f"{texto} %", f"% {texto}", f"% {texto} %"]


def coincide_busqueda(texto_normalizado: str, consulta_normalizada: str) -> bool:
    """Coincidencia en memoria equivalente a la búsqueda del repositorio."""

    variantes = variantes_numericas(consulta_normalizada)
    if not variantes:
        return True
    if len(variantes) > 1:
        acotado = f" {texto_normalizado} "
        return any(f" {variante} " in acotado for variante in variantes)
    return consulta_normalizada in texto_normalizado


def variantes_numericas(texto: str, maximo: int = 12) -> list[str]:
    """Genera variantes de un texto escrito con números en palabra, cifra o romano.

    Permite que "gardenia dos", "gardenia 2" y "gardenia ii" se consideren
    equivalentes al buscar.
    """

    opciones: list[tuple[str, ...]] = []
    for token in texto.split():
        numero = _numero_de_token(token)
        if numero is None:
            opciones.append((token,))
            continue
        alternativas = [token]
        for candidato in (str(numero), _ROMANOS[numero], _NUMERO_PALABRA[numero]):
            if candidato not in alternativas:
                alternativas.append(candidato)
        opciones.append(tuple(alternativas))

    combinaciones = [""]
    for alternativas in opciones:
        nuevas: list[str] = []
        for base in combinaciones:
            for alternativa in alternativas:
                nuevas.append(f"{base} {alternativa}".strip())
                if len(nuevas) >= maximo:
                    break
            if len(nuevas) >= maximo:
                break
        combinaciones = nuevas

    resultado: list[str] = []
    vistas: set[str] = set()
    for combinacion in combinaciones:
        if combinacion and combinacion not in vistas:
            vistas.add(combinacion)
            resultado.append(combinacion)
    return resultado


def make_hash(*parts: str) -> str:
    normalized = "|".join(normalize_text(part) for part in parts if part)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def round_coord(value: float, decimals: int = 5) -> float:
    return round(float(value), decimals)

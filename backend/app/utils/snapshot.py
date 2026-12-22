from __future__ import annotations

import base64
import hashlib
import json
import zlib
from typing import Any


def json_canonico(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def hash_json(value: Any) -> str:
    return hashlib.sha256(json_canonico(value).encode("utf-8")).hexdigest()


def comprimir_json(value: Any) -> str:
    raw = json_canonico(value).encode("utf-8")
    return base64.b64encode(zlib.compress(raw, level=9)).decode("ascii")


def descomprimir_json(value: str | None) -> Any:
    if not value:
        return None
    raw = zlib.decompress(base64.b64decode(value.encode("ascii")))
    return json.loads(raw.decode("utf-8"))

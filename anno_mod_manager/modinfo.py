"""Läser modinfo.json på ett förlåtande sätt.

Spelets laddare är tolerant mot småfel. Vissa publicerade mods har tecken
inkodade i cp1252 eller JSON som inte är helt giltig (t.ex. ett efterföljande
komma). Vi gör samma sak: läser så mycket vi kan och rapporterar felet om
inget går att läsa.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .models import ModEntry

_TRAILING_COMMA = re.compile(r",(\s*[}\]])")


class ModInfoError(ValueError):
    """modinfo.json gick inte att tolka."""


def decode_json_bytes(raw: bytes) -> str:
    """Avkodar rådata: utf-8 med BOM först, därefter cp1252."""
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_json_lenient(raw: bytes) -> dict:
    """Tolkar modinfo.json och returnerar ett dict, eller kastar ModInfoError."""
    text = decode_json_bytes(raw).strip()
    if not text:
        raise ModInfoError("tom fil")
    last_error: json.JSONDecodeError | None = None
    for candidate in (text, _TRAILING_COMMA.sub(r"\1", text)):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError as exc:
            last_error = exc
            continue
        if isinstance(data, dict):
            return data
        raise ModInfoError("förväntade ett JSON-objekt")
    assert last_error is not None
    raise ModInfoError(f"ogiltig JSON: {last_error.msg} (rad {last_error.lineno})")


def localized(value: object, language: str = "English") -> str:
    """Plockar ut en text ur ett lokaliserat fält, t.ex. ModName."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in (language, "English"):
            text = value.get(key)
            if isinstance(text, str) and text.strip():
                return text.strip()
        for text in value.values():
            if isinstance(text, str) and text.strip():
                return text.strip()
    return ""


def _str_list(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value.strip(),) if value.strip() else ()
    if isinstance(value, (list, tuple)):
        return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())
    return ()


def _uniq(items: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return tuple(out)


def mod_from_modinfo(
    data: dict,
    *,
    package_key: str,
    source: str,
    path: Path,
    fallback_id: str,
    fallback_name: str,
) -> ModEntry:
    """Bygger en ModEntry av ett tolkat modinfo.json.

    Saknar moden ModID används mappens namn, precis som laddaren gör.
    """
    mod_id = str(data.get("ModID") or "").strip() or fallback_id
    name = localized(data.get("ModName")) or fallback_name
    creator = data.get("CreatorName")
    deprecated = _uniq(_str_list(data.get("DeprecateIds")) + _str_list(data.get("DepecrateIds")))
    return ModEntry(
        mod_id=mod_id,
        name=name,
        version=str(data.get("Version") or "").strip(),
        category=localized(data.get("Category")),
        creator=creator.strip() if isinstance(creator, str) else "",
        package_key=package_key,
        path=path,
        source=source,
        dependencies=_uniq(_str_list(data.get("ModDependencies"))),
        load_after=_uniq(_str_list(data.get("LoadAfterIds"))),
        incompatible=_uniq(_str_list(data.get("IncompatibleIds"))),
    )

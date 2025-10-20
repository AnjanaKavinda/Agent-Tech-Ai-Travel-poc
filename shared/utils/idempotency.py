import hashlib
from typing import Any

def canonical_key(*parts: Any) -> str:
    s = "||".join("" if p is None else str(p) for p in parts)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

"""
Almacén tipado para confirmed_links.json.

Reemplaza los 37+ load_confirmations() / save_confirmations() dispersos en testigos/app.py
con un único punto de acceso que mantiene el JSON en memoria entre llamadas del mismo ciclo
de render, y lo persiste a disco mediante save().
"""

from __future__ import annotations

import copy
from pathlib import Path

from modules.shared.json_store import read_json, write_json


_EMPTY: dict = {
    'same': {},
    'different': [],
    'event_groups': {},
    'status': {},
    'gramps_links': {'confirmed': {}, 'discarded': []},
    'decisions_log': [],
}


def _ensure_keys(data: dict) -> dict:
    data.setdefault('same', {})
    data.setdefault('different', [])
    data.setdefault('event_groups', {})
    data.setdefault('status', {})
    data.setdefault('gramps_links', {'confirmed': {}, 'discarded': []})
    data.setdefault('decisions_log', [])
    gl = data['gramps_links']
    gl.setdefault('confirmed', {})
    gl.setdefault('discarded', [])
    return data


class ConfirmedLinksStore:
    """
    Acceso tipado a confirmed_links.json con caché en memoria.

    Ciclo de uso:
        store.load()                # lee disco → caché
        conf = store.get_all()      # accede a caché (por referencia)
        store.confirm_same(...)     # modifica caché
        store.save()                # caché → disco
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._data: dict = copy.deepcopy(_EMPTY)

    # ── Ciclo de vida ─────────────────────────────────────────────────────────

    def load(self) -> None:
        """Lee disco → caché. Siempre re-lee (no idempotente) para reflejar cambios externos.

        Si el fichero está corrupto, read_json lo aparta como .corrupt-<ts>
        antes de devolver vacío, de modo que un save() posterior no destruye
        las confirmaciones originales.
        """
        if not self._path.exists():
            self._data = _ensure_keys({})
            try:
                write_json(self._path, self._data)
            except Exception:
                pass
            return
        data = read_json(self._path, default={}, expected_type=dict)
        self._data = _ensure_keys(data)

    def save(self, user: str = "admin") -> bool:
        """Escribe caché → disco (escritura atómica)."""
        import datetime as _dt
        try:
            self._data.setdefault('meta', {})
            self._data['meta']['last_modified'] = _dt.datetime.now(_dt.timezone.utc).isoformat()
            self._data['meta']['by'] = user
            write_json(self._path, self._data)
            return True
        except Exception:
            return False

    def save_dict(self, data: dict, user: str = "admin") -> bool:
        """Reemplaza la caché con `data` y escribe a disco. Compatibilidad con save_confirmations(conf)."""
        self._data = _ensure_keys(data)
        return self.save(user=user)

    def reload(self) -> None:
        """Alias explícito de load() para code clarity."""
        self.load()

    # ── Lecturas (acceden a caché) ────────────────────────────────────────────

    def get_all(self) -> dict:
        """Devuelve la caché interna por referencia. Mutar el resultado modifica la caché."""
        return self._data

    def get_canonical(self, name: str) -> str:
        """Nombre canónico para `name`, o el propio `name` si no hay confirmación."""
        for canon, names in self._data.get('same', {}).items():
            if name == canon or name in names:
                return canon
        return name

    def is_same(self, a: str, b: str) -> bool:
        for canon, names in self._data.get('same', {}).items():
            group = {canon} | set(names)
            if a in group and b in group:
                return True
        return False

    def is_different(self, a: str, b: str) -> bool:
        for pair in self._data.get('different', []):
            if set(pair) == {a, b}:
                return True
        return False

    def get_gramps_link(self, name: str) -> 'dict | None':
        return self._data.get('gramps_links', {}).get('confirmed', {}).get(name)

    def get_status(self, key: str) -> 'dict | None':
        return self._data.get('status', {}).get(key)

    def get_event_groups(self) -> dict:
        return self._data.get('event_groups', {})

    def get_decisions_log(self) -> list:
        return self._data.get('decisions_log', [])

    # ── Escrituras (modifican caché; llamar a save() para persistir) ──────────

    def _log_decision(self, action: str, user: str, **fields) -> None:
        """
        Añade una entrada al log cronológico de decisiones (decisions_log).

        Aditivo y de solo lectura para el resto del store: no reemplaza ni
        reestructura 'same'/'different'/'gramps_links', que siguen siendo la
        fuente de verdad para su lógica respectiva. Este log solo sirve para
        reconstruir una cronología legible (bitácora de investigación) y, en
        el futuro, para calibración de pesos por región.
        """
        import datetime as _dt
        entry = {
            'action': action,
            'user': user,
            'timestamp': _dt.datetime.now(_dt.timezone.utc).isoformat(),
        }
        entry.update(fields)
        self._data.setdefault('decisions_log', []).append(entry)

    def confirm_same(self, canon: str, raw: str, user: str = "admin") -> None:
        same = self._data.setdefault('same', {})
        names = same.setdefault(canon, [])
        if raw != canon and raw not in names:
            names.append(raw)
            self._log_decision('confirm_same', user, canon=canon, raw=raw)

    def reject_pair(self, a: str, b: str, user: str = "admin") -> None:
        diff = self._data.setdefault('different', [])
        if [a, b] not in diff and [b, a] not in diff:
            diff.append([a, b])
            self._log_decision('reject_pair', user, a=a, b=b)

    def link_to_gramps(self, name: str, pid: str, pname: str, user: str = "admin") -> None:
        gl = self._data.setdefault('gramps_links', {'confirmed': {}, 'discarded': []})
        existing = gl['confirmed'].get(name, {})
        gl['confirmed'][name] = {'pid': pid, 'name': pname, 'note': existing.get('note', '')}
        self._log_decision('link_to_gramps', user, name=name, pid=pid, pname=pname)

    def set_link_note(self, name: str, note: str) -> None:
        gl = self._data.setdefault('gramps_links', {'confirmed': {}, 'discarded': []})
        if name in gl['confirmed']:
            gl['confirmed'][name]['note'] = note

    def get_link_note(self, name: str) -> str:
        return self._data.get('gramps_links', {}).get('confirmed', {}).get(name, {}).get('note', '')

    def discard_gramps_link(self, name: str, user: str = "admin") -> None:
        gl = self._data.setdefault('gramps_links', {'confirmed': {}, 'discarded': []})
        if name in gl.get('confirmed', {}):
            del gl['confirmed'][name]
        discarded = gl.setdefault('discarded', [])
        if name not in discarded:
            discarded.append(name)
            self._log_decision('discard_gramps_link', user, name=name)

    def restore_gramps_link(self, name: str) -> None:
        """Elimina un testigo de la lista de descartados, dejándolo sin decisión."""
        gl = self._data.setdefault('gramps_links', {'confirmed': {}, 'discarded': []})
        discarded = gl.setdefault('discarded', [])
        if name in discarded:
            discarded.remove(name)

    def set_event_group(self, gid: str, events: list) -> None:
        self._data.setdefault('event_groups', {})[gid] = events

    def set_status(self, key: str, state: str, user: str = "admin") -> None:
        import datetime as _dt
        self._data.setdefault('status', {})[key] = {
            'state': state,
            'timestamp': _dt.datetime.now(_dt.timezone.utc).isoformat(),
            'user': user,
        }

"""
Detector de tradición de nombres (onomástica generacional) — idea 3 del
brainstorming de nuevas funcionalidades.

Importante — replanteamiento tras revisar las fuentes (ver conversación de
diseño): la regla popular "1er hijo varón = nombre del abuelo paterno, 2º
hijo varón = abuelo materno, 1ª hija = abuela paterna, 2ª hija = abuela
materna" es ampliamente repetida en genealogía hispanohablante pero NO es
una norma histórica documentada con rigor y de aplicación universal — su
prevalencia real varía mucho por región, época y clase social.

Por eso este módulo NO asume el patrón como verdad de partida. En su lugar:
  1. Mide su cumplimiento empíricamente dentro del propio árbol cargado.
  2. Agrupa esa medición por región (lugar de nacimiento/bautismo del hijo),
     porque la prevalencia real varía por zona.
  3. Solo reporta una tasa cuando hay suficientes casos en esa región
     (umbral mínimo configurable) — si no los hay, dice explícitamente
     "sin evidencia suficiente", nunca inventa una tasa con 2-3 casos.
  4. Usa esa tasa medida (no un peso arbitrario) como fuerza de la señal
     bayesiana cuando se usa como evidencia adicional en Family Completion.

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from modules.shared.santoral import extract_given_name_tokens
from modules.shared.utils import normalize_name

# Posiciones de nacimiento cubiertas por el patrón clásico. Los índices son
# 0-based dentro de la secuencia de hijos del mismo sexo, ordenados por año.
# ('grandparent_role', posición_0_based_dentro_de_su_sexo)
_NAMING_RULES = [
    ("paternal_grandfather", "M", 0),  # 1er hijo varón → abuelo paterno
    ("maternal_grandfather", "M", 1),  # 2º hijo varón  → abuelo materno
    ("paternal_grandmother", "F", 0),  # 1ª hija        → abuela paterna
    ("maternal_grandmother", "F", 1),  # 2ª hija        → abuela materna
]

_UNKNOWN_REGION = "(lugar desconocido)"


@dataclass
class NamingCheck:
    child_id: str
    child_name: str
    rule: str                    # p.ej. 'paternal_grandfather'
    region: str
    matched: Optional[bool]      # None si falta el abuelo/a de referencia
    grandparent_name: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Índices auxiliares
# ─────────────────────────────────────────────────────────────────────────────

def build_child_to_family_index(families_ext: dict) -> dict[str, str]:
    """{child_id: family_id} — familia en la que la persona aparece como hija."""
    index: dict[str, str] = {}
    for fid, fam in families_ext.items():
        for cid in fam.get("children", []):
            index[cid] = fid
    return index


def get_parents_of(person_id: str, families_ext: dict, child_to_family: dict) -> tuple[Optional[str], Optional[str]]:
    """(father_id, mother_id) de la familia donde person_id es hijo/a, o (None, None)."""
    fid = child_to_family.get(person_id)
    if not fid:
        return None, None
    fam = families_ext.get(fid, {})
    return fam.get("husband"), fam.get("wife")


def _region_of(person_ext_entry: dict) -> str:
    place = person_ext_entry.get("birth_place") or person_ext_entry.get("baptism_place")
    return normalize_name(place) if place else _UNKNOWN_REGION


def _first_given_name(person_ext_entry: dict) -> Optional[str]:
    """Primer token de nombre de pila (no apellido) de una entrada people_ext."""
    tokens = extract_given_name_tokens(person_ext_entry.get("name", ""))
    return tokens[0] if tokens else None


def _given_name_tokens_match(child_tokens: list[str], grandparent_first_token: Optional[str]) -> bool:
    """
    True si CUALQUIERA de los nombres de pila del niño (nombres compuestos
    incluidos, p.ej. 'María Petronila') coincide con el nombre de pila del
    abuelo/a de referencia. Comparación normalizada (acentos/mayúsculas).
    """
    if not grandparent_first_token:
        return False
    target = normalize_name(grandparent_first_token)
    return any(normalize_name(tok) == target for tok in child_tokens)


# ─────────────────────────────────────────────────────────────────────────────
# Detección por familia
# ─────────────────────────────────────────────────────────────────────────────

def find_grandparent_naming_matches(people_ext: dict, families_ext: dict) -> list[NamingCheck]:
    """
    Recorre todas las familias del árbol y, para cada una, comprueba las 4
    posiciones del patrón clásico (ver _NAMING_RULES) contra los abuelos
    reales del árbol (remontando la generación anterior vía
    get_parents_of). Devuelve una entrada NamingCheck por posición
    evaluable encontrada (matched=None si el abuelo/a de referencia no
    consta en el árbol — no cuenta como incumplimiento, es dato faltante).
    """
    child_to_family = build_child_to_family_index(families_ext)
    checks: list[NamingCheck] = []

    for fid, fam in families_ext.items():
        father_id = fam.get("husband")
        mother_id = fam.get("wife")

        paternal_grandfather_id, paternal_grandmother_id = (
            get_parents_of(father_id, families_ext, child_to_family) if father_id else (None, None)
        )
        maternal_grandfather_id, maternal_grandmother_id = (
            get_parents_of(mother_id, families_ext, child_to_family) if mother_id else (None, None)
        )

        reference_by_role = {
            "paternal_grandfather": paternal_grandfather_id,
            "maternal_grandfather": maternal_grandfather_id,
            "paternal_grandmother": paternal_grandmother_id,
            "maternal_grandmother": maternal_grandmother_id,
        }

        # Ordenar hijos por sexo y año de nacimiento
        children_by_sex: dict[str, list[tuple[int, str]]] = defaultdict(list)
        for cid in fam.get("children", []):
            cp = people_ext.get(cid, {})
            sex = cp.get("sex")
            year = cp.get("birth_year") or cp.get("baptism_year")
            if sex in ("M", "F") and year:
                children_by_sex[sex].append((year, cid))
        for sex in children_by_sex:
            children_by_sex[sex].sort(key=lambda t: t[0])

        for role, sex, position in _NAMING_RULES:
            ordered = children_by_sex.get(sex, [])
            if len(ordered) <= position:
                continue
            _, child_id = ordered[position]
            child_entry = people_ext.get(child_id, {})

            grandparent_id = reference_by_role[role]
            grandparent_entry = people_ext.get(grandparent_id, {}) if grandparent_id else None
            grandparent_name_token = _first_given_name(grandparent_entry) if grandparent_entry else None

            child_tokens = extract_given_name_tokens(child_entry.get("name", ""))
            region = _region_of(child_entry)

            if grandparent_name_token is None:
                matched = None
            else:
                matched = _given_name_tokens_match(child_tokens, grandparent_name_token)

            checks.append(NamingCheck(
                child_id=child_id,
                child_name=child_entry.get("name", child_id),
                rule=role,
                region=region,
                matched=matched,
                grandparent_name=grandparent_entry.get("name") if grandparent_entry else None,
            ))

    return checks


# ─────────────────────────────────────────────────────────────────────────────
# Agregación regional con umbral de confianza
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class RegionalNamingStats:
    region: str
    rule: str
    n_evaluable: int   # casos donde el abuelo/a de referencia es conocido
    n_matched: int
    rate: Optional[float]   # None si n_evaluable < min_cases


def compute_regional_naming_stats(checks: list[NamingCheck], min_cases: int = 8) -> dict[str, dict[str, RegionalNamingStats]]:
    """
    Agrupa los NamingCheck (con matched != None) por región y regla,
    devolviendo {region: {rule: RegionalNamingStats}}.

    Si una región tiene menos de `min_cases` casos evaluables para una
    regla dada, rate=None explícitamente — nunca se rellena con un valor
    global ni se inventa una tasa con evidencia insuficiente. El llamante
    decide si quiere hacer fallback a una región más amplia (no lo hace
    este módulo: no tiene forma de saber qué agrupación geográfica más
    amplia es válida sin una jerarquía de lugares, que no está disponible
    de forma fiable en los datos GRAMPS de este proyecto).
    """
    buckets: dict[tuple[str, str], list[NamingCheck]] = defaultdict(list)
    for c in checks:
        if c.matched is None:
            continue
        buckets[(c.region, c.rule)].append(c)

    result: dict[str, dict[str, RegionalNamingStats]] = defaultdict(dict)
    for (region, rule), items in buckets.items():
        n = len(items)
        n_matched = sum(1 for c in items if c.matched)
        rate = (n_matched / n) if n >= min_cases else None
        result[region][rule] = RegionalNamingStats(
            region=region, rule=rule, n_evaluable=n, n_matched=n_matched, rate=rate,
        )
    return dict(result)


def get_stat_for(
    regional_stats: dict[str, dict[str, RegionalNamingStats]],
    region: str,
    rule: str,
) -> Optional[RegionalNamingStats]:
    """Acceso directo con el mismo umbral de confianza ya aplicado en compute_regional_naming_stats."""
    return regional_stats.get(region, {}).get(rule)

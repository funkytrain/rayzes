"""
Patrón de padrinazgo local — idea 11 del brainstorming de nuevas
funcionalidades.

Mide, dentro del propio árbol y agrupado por región (lugar del evento en el
que actuó el padrino/madrina), la distribución empírica de tipos de
relación de parentesco entre testigos confirmados como familiares y el
sujeto del evento — usando las confirmaciones ya hechas en "Posibles
familiares por apellido" (modules/testigos/possible_relatives.py) con el
nuevo campo relationship_type.

Mismo criterio que modules/shared/onomastics.py: no asume ninguna
distribución de partida (p.ej. "la mayoría son tíos maternos") — la mide
contra los datos reales de cada árbol y solo la reporta cuando hay
suficientes confirmaciones con relationship_type anotado en esa región.

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Optional

from modules.shared.utils import normalize_name

_UNKNOWN_REGION = "(lugar desconocido)"


@dataclass
class RegionalGodparentStats:
    region: str
    n_annotated: int                    # confirmados con relationship_type no vacío
    distribution: dict[str, float]       # {relationship_type: proporción}, solo si n >= min_cases
    counts: dict[str, int]               # conteo bruto, siempre disponible


def _region_of(possible_relative) -> str:
    place = getattr(possible_relative, "event_place", "") or ""
    return normalize_name(place) if place.strip() else _UNKNOWN_REGION


def compute_regional_godparent_stats(
    relatives: dict,
    min_cases: int = 8,
) -> dict[str, RegionalGodparentStats]:
    """
    relatives: dict {event_id: PossibleRelative} tal como lo produce
    modules/testigos/possible_relatives.py (vía possible_relatives_from_dict
    o detect_possible_relatives).

    Solo se consideran entradas con review_result == 'confirmed_relative' Y
    relationship_type no vacío (el usuario puede confirmar sin anotar el
    tipo de relación; esas entradas no aportan a la distribución, pero sí
    demuestran que hay un familiar real, solo que sin detalle).

    Devuelve {region: RegionalGodparentStats}. distribution queda {} si
    n_annotated < min_cases para esa región — mismo criterio de confianza
    mínima que compute_regional_naming_stats en onomastics.py.
    """
    by_region: dict[str, list[str]] = defaultdict(list)

    for r in relatives.values():
        if getattr(r, "review_result", "") != "confirmed_relative":
            continue
        rel_type = getattr(r, "relationship_type", "") or ""
        if not rel_type:
            continue
        by_region[_region_of(r)].append(rel_type)

    result: dict[str, RegionalGodparentStats] = {}
    for region, rel_types in by_region.items():
        counts = dict(Counter(rel_types))
        n = len(rel_types)
        distribution = (
            {k: v / n for k, v in counts.items()} if n >= min_cases else {}
        )
        result[region] = RegionalGodparentStats(
            region=region, n_annotated=n, distribution=distribution, counts=counts,
        )
    return result


def most_likely_relationship(
    regional_stats: dict[str, RegionalGodparentStats],
    region: str,
) -> Optional[tuple[str, float, int]]:
    """
    (relationship_type, proporción, n_annotated) más frecuente en `region`,
    o None si la región no tiene suficientes casos anotados (distribution
    vacía) o no hay datos en absoluto para esa región.
    """
    stat = regional_stats.get(region)
    if stat is None or not stat.distribution:
        return None
    rel_type, proportion = max(stat.distribution.items(), key=lambda kv: kv[1])
    return rel_type, proportion, stat.n_annotated

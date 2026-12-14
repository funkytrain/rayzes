# ============================================================
# modules/general/app.py — Sección General de Rayzes
# Sub-páginas: Extremos del árbol | Inconsistencias
# ============================================================

import streamlit as st
from modules.shared.ui import section_header, card
import pandas as pd
import networkx as nx
import xml.etree.ElementTree as ET
import json
import re
import statistics
import math
import hashlib
from collections import defaultdict
from pathlib import Path
from io import StringIO

from translations import t, get_lang
from modules.shared.utils import strip_ns, safe_year as safe_int_year, haversine_km as _haversine_km, normalize_name as _norm_name
from modules.shared.gramps_parser import parse_gramps as _parse_gramps_shared

from modules.shared import paths as _paths

DATA_DIR = _paths.DATA_DIR
RECORD_DATES_FILE = _paths.RECORD_DATES_FILE
DISMISSED_FILE = _paths.DISMISSED_INCONSISTENCIES_FILE
HISTORICAL_DIR = _paths.HISTORICAL_DIR

TODAY_YEAR = 2026

# ============================================================
# Utilities — strip_ns, safe_int_year, _haversine_km, _norm_name → modules.shared.utils
# ============================================================

def text_of(elem):
    if elem is None:
        return None
    if elem.text and elem.text.strip():
        return elem.text.strip()
    return None


def safe_percentile(data, p):
    """p en 0..100, retorna el valor en ese percentil."""
    if not data:
        return None
    sorted_data = sorted(data)
    n = len(sorted_data)
    idx = p / 100.0 * (n - 1)
    lo = int(idx)
    hi = min(lo + 1, n - 1)
    return sorted_data[lo] + (idx - lo) * (sorted_data[hi] - sorted_data[lo])


# ============================================================
# Parser extendido de GRAMPS XML
# ============================================================

def parse_gramps_extended(content_bytes: bytes):
    """
    Parsea un archivo GRAMPS XML y extrae personas y familias.
    Delega al parser unificado GrampsDB de modules.shared.gramps_parser.

    Retorna:
      people_ext: {pid: {id, name, sex, birth_year, birth_place,
                          baptism_year, baptism_place, death_year, death_place,
                          has_parents, events: [{type, year, place}], notes}}
      families_ext: {fid: {id, husband, wife, children, marriage_year,
                            marriage_place, marriage_notes}}
    """
    if content_bytes[:4] == b'PK':
        st.error(t("package_error"))
        return {}, {}
    try:
        db = _parse_gramps_shared(content_bytes)
    except ValueError as e:
        st.error(str(e))
        return {}, {}
    except Exception as e:
        st.error(t("xml_error").format(e))
        return {}, {}
    return db.to_persons_ext(), db.to_families_ext()


# ============================================================
# Grafo de pedigree (copiado de consanguinidad/app.py:694)
# ============================================================

def build_graph(people, families):
    G = nx.DiGraph()
    for pid, pdata in people.items():
        G.add_node(pid, **{k: v for k, v in pdata.items() if not isinstance(v, list)})
    for fid, fdata in families.items():
        parents = []
        if fdata.get('husband'):
            parents.append(fdata['husband'])
        if fdata.get('wife'):
            parents.append(fdata['wife'])
        for child in fdata.get('children', []):
            for par in parents:
                if par and par in G.nodes and child in G.nodes:
                    G.add_edge(par, child)
    return G


# ============================================================
# Individuos extremos (sin padres conocidos)
# ============================================================

def find_leaf_individuals(people_ext, families_ext):
    """Retorna lista de person_ids sin padres conocidos en ninguna familia."""
    return [pid for pid, p in people_ext.items() if not p.get('has_parents', False)]


# ============================================================
# Estadísticas derivadas del propio archivo
# ============================================================

def compute_file_statistics(people_ext, families_ext):
    """Calcula estadísticas genealógicas globales del árbol."""
    marriage_ages_m = []
    marriage_ages_f = []
    inter_birth_intervals = []
    parenthood_ages = []
    mother_age_last_child = []
    father_age_last_child = []

    for fid, fam in families_ext.items():
        m_year = fam.get('marriage_year')

        # Edades al matrimonio
        for role, sex_expected in [('husband', 'M'), ('wife', 'F')]:
            pid = fam.get(role)
            if pid is None:
                continue
            p = people_ext.get(pid, {})
            birth = p.get('birth_year') or p.get('baptism_year')
            if birth and m_year and m_year > birth:
                age = m_year - birth
                if 10 <= age <= 100:
                    if sex_expected == 'M':
                        marriage_ages_m.append(age)
                    else:
                        marriage_ages_f.append(age)

        # Hijos con año conocido
        children_years = sorted([
            y for y in (
                people_ext.get(cid, {}).get('birth_year') or
                people_ext.get(cid, {}).get('baptism_year')
                for cid in fam.get('children', [])
            ) if y
        ])

        # Intervalos entre hermanos (en meses, aprox. año * 12)
        for i in range(1, len(children_years)):
            interval_months = (children_years[i] - children_years[i - 1]) * 12
            if 0 < interval_months < 600:
                inter_birth_intervals.append(interval_months)

        if children_years:
            first_child_year = children_years[0]
            last_child_year = children_years[-1]

            for role in ['husband', 'wife']:
                pid = fam.get(role)
                if pid:
                    birth = people_ext.get(pid, {}).get('birth_year') or \
                            people_ext.get(pid, {}).get('baptism_year')
                    if birth:
                        age_first = first_child_year - birth
                        if 14 <= age_first <= 70:
                            parenthood_ages.append(age_first)
                        age_last = last_child_year - birth
                        if role == 'wife' and 14 <= age_last <= 70:
                            mother_age_last_child.append(age_last)
                        elif role == 'husband' and 14 <= age_last <= 90:
                            father_age_last_child.append(age_last)

    def stats_for(data):
        if not data:
            return {'median': None, 'p5': None, 'p95': None, 'n': 0}
        return {
            'median': round(statistics.median(data), 1),
            'p5': round(safe_percentile(data, 5), 1),
            'p95': round(safe_percentile(data, 95), 1),
            'n': len(data),
        }

    return {
        'marriage_age_m': stats_for(marriage_ages_m),
        'marriage_age_f': stats_for(marriage_ages_f),
        'inter_birth': stats_for(inter_birth_intervals),
        'parenthood_age': stats_for(parenthood_ages),
        'mother_age_last': stats_for(mother_age_last_child),
        'father_age_last': stats_for(father_age_last_child),
    }


def compute_windowed_stats(people_ext, families_ext, window=50):
    """
    Estadísticas agrupadas en ventanas de `window` años según el año de matrimonio.
    Retorna dict: era_start -> {marriage_age_m, marriage_age_f, parenthood_age} (solo medianas).
    """
    era_data = defaultdict(lambda: {'marriage_ages_m': [], 'marriage_ages_f': [],
                                     'parenthood_ages': []})

    for fid, fam in families_ext.items():
        m_year = fam.get('marriage_year')
        if m_year is None:
            continue
        era = (m_year // window) * window

        for role, sex_expected in [('husband', 'M'), ('wife', 'F')]:
            pid = fam.get(role)
            if not pid:
                continue
            p = people_ext.get(pid, {})
            birth = p.get('birth_year') or p.get('baptism_year')
            if birth and m_year > birth:
                age = m_year - birth
                if 10 <= age <= 100:
                    if sex_expected == 'M':
                        era_data[era]['marriage_ages_m'].append(age)
                    else:
                        era_data[era]['marriage_ages_f'].append(age)

        children_years = sorted([
            y for y in (
                people_ext.get(cid, {}).get('birth_year') or
                people_ext.get(cid, {}).get('baptism_year')
                for cid in fam.get('children', [])
            ) if y
        ])
        if children_years:
            first_child_year = children_years[0]
            for role in ['husband', 'wife']:
                pid = fam.get(role)
                if pid:
                    birth = people_ext.get(pid, {}).get('birth_year') or \
                            people_ext.get(pid, {}).get('baptism_year')
                    if birth:
                        age_first = first_child_year - birth
                        if 14 <= age_first <= 70:
                            era_data[era]['parenthood_ages'].append(age_first)

    result = {}
    for era, data in era_data.items():
        result[era] = {
            'median_marriage_age_m': statistics.median(data['marriage_ages_m'])
                if data['marriage_ages_m'] else None,
            'median_marriage_age_f': statistics.median(data['marriage_ages_f'])
                if data['marriage_ages_f'] else None,
            'median_parenthood_age': statistics.median(data['parenthood_ages'])
                if data['parenthood_ages'] else None,
        }
    return result


# ============================================================
# Cálculo de viabilidad de investigación
# ============================================================

def _estimate_birth_year_from_descendants(leaf_id, people_ext, families_ext, stats, windowed_stats, window=50):
    """
    Estima el año de nacimiento de leaf_id a partir de sus descendientes cuando no hay
    fecha directa. Estrategia:
      1. Busca el hijo más antiguo con año conocido → resta la mediana de edad al primer hijo.
      2. Si no hay hijos con año, busca el nieto más antiguo → resta dos medianas.
    Retorna (estimated_year, precision) donde precision es 'child' o 'grandchild', o (None, None).
    """
    median_parenthood = stats.get('parenthood_age', {}).get('median') or 28

    # Hijos directos del individuo
    child_ids = []
    for fam in families_ext.values():
        if fam.get('husband') == leaf_id or fam.get('wife') == leaf_id:
            child_ids.extend(fam.get('children', []))

    child_years = sorted(
        y for cid in child_ids
        for y in [(people_ext.get(cid, {}).get('birth_year') or
                   people_ext.get(cid, {}).get('baptism_year'))]
        if y
    )

    if child_years:
        oldest_child_year = child_years[0]
        # Ajustar mediana según la era del hijo si hay windowed_stats
        era = (oldest_child_year // window) * window
        era_stats = windowed_stats.get(era, {})
        mp = era_stats.get('median_parenthood_age') or median_parenthood
        return round(oldest_child_year - mp), 'child'

    # Sin hijos con año → buscar nietos
    grandchild_years = []
    for cid in child_ids:
        for fam in families_ext.values():
            if fam.get('husband') == cid or fam.get('wife') == cid:
                for gcid in fam.get('children', []):
                    y = (people_ext.get(gcid, {}).get('birth_year') or
                         people_ext.get(gcid, {}).get('baptism_year'))
                    if y:
                        grandchild_years.append(y)

    if grandchild_years:
        oldest_gc_year = min(grandchild_years)
        era = (oldest_gc_year // window) * window
        era_stats = windowed_stats.get(era, {})
        mp = era_stats.get('median_parenthood_age') or median_parenthood
        # Dos generaciones de distancia
        return round(oldest_gc_year - 2 * mp), 'grandchild'

    return None, None


def compute_feasibility(leaf_id, people_ext, families_ext, stats, windowed_stats, record_dates, window=50):
    """
    Para un individuo extremo, calcula la viabilidad de continuar la investigación.
    Retorna: {'estimated_parent_birth': int|None, 'feasibility': 'possible'|'unlikely'|'unknown',
              'birth_year_estimated': bool}
    """
    p = people_ext.get(leaf_id, {})
    birth_year = p.get('birth_year') or p.get('baptism_year')
    birth_place = p.get('birth_place') or p.get('baptism_place')
    if not birth_place:
        birth_place, _ = _infer_place_from_children(leaf_id, people_ext, families_ext)
    birth_year_estimated = False

    if birth_year is None:
        # Intentar estimar el año de nacimiento a partir de descendientes
        birth_year, _ = _estimate_birth_year_from_descendants(
            leaf_id, people_ext, families_ext, stats, windowed_stats, window
        )
        if birth_year is not None:
            birth_year_estimated = True
        else:
            return {'estimated_parent_birth': None, 'feasibility': 'unknown', 'birth_year_estimated': False}

    # Obtener mediana parenthood_age para la era
    era = (birth_year // window) * window
    era_stats = windowed_stats.get(era, {})
    median_parenthood = (
        era_stats.get('median_parenthood_age')
        or stats.get('parenthood_age', {}).get('median')
        or 28
    )

    estimated_parent_birth = round(birth_year - median_parenthood)

    # Buscar fecha de registros del lugar
    oldest_baptism = None
    if birth_place and birth_place in record_dates:
        oldest_baptism = record_dates[birth_place].get('baptism')

    if oldest_baptism is not None and estimated_parent_birth is not None:
        if estimated_parent_birth > oldest_baptism:
            feasibility = 'possible'
        else:
            feasibility = 'unlikely'
    else:
        feasibility = 'unknown'

    return {'estimated_parent_birth': estimated_parent_birth, 'feasibility': feasibility,
            'birth_year_estimated': birth_year_estimated}


# ============================================================
# Helpers de detección por notas
# ============================================================

# Palabras que indican viudedad en notas (español e inglés, con variantes)
_WIDOW_KEYWORDS = [
    'viuda',         # viuda (femenino)
    'viudo',         # viudo (masculino)
    'viudez',        # viudez
    'viudedad',
    'widower',
    'widowed',
    ' widow ',       # widow como palabra sola (con espacios para evitar parciales)
    'viuv',          # variante ortográfica antigua
]

# Negaciones que invalidan la mención de viudedad en la misma frase
_WIDOW_NEGATIONS = ['no era viud', 'no era widow', 'no era viuv', 'nunca viud']

# Palabras que indican que los niños SON gemelos en notas
_TWIN_KEYWORDS = [
    'gemelo', 'gemela',
    'mellizo', 'melliza',
    'twin',
    'gemelar',
]


def _notes_mention_widowhood(texts: list) -> bool:
    """
    Devuelve True si algún texto de nota menciona viudedad de forma afirmativa.
    Excluye menciones en contexto negativo ('no era viudo').
    """
    combined = ' '.join(texts).lower()
    # Primero comprobar si hay una negación explícita
    if any(neg in combined for neg in _WIDOW_NEGATIONS):
        return False
    return any(kw in combined for kw in _WIDOW_KEYWORDS)


def _notes_mention_twins(texts: list) -> bool:
    """Devuelve True si algún texto de nota confirma que son gemelos."""
    combined = ' '.join(texts).lower()
    return any(kw in combined for kw in _TWIN_KEYWORDS)


def _person_notes(pid, people_ext):
    """Retorna la lista de textos de notas de una persona."""
    return people_ext.get(pid, {}).get('notes', [])


# ============================================================
# Detección de inconsistencias
# ============================================================

def detect_inconsistencies(people_ext, families_ext, stats, G=None, baptism_dates=None):
    """
    Detecta errores y anomalías genealógicas. Retorna lista de dicts:
    {pid, name, gramps_id, category, detail, severity}

    baptism_dates: dict opcional {gramps_id: date_iso} — ver
    modules/shared/santoral.build_baptism_date_map(). Si se proporciona,
    añade la categoría E (onomástica/santoral), siempre con severidad 'info'
    (nunca 'warning'/'error': el santoral es orientativo, varía por diócesis
    y época, y una no-coincidencia no es una anomalía genealógica real).
    Si se omite, el comportamiento es idéntico al de antes de introducir
    esta categoría — no afecta a los call sites existentes.
    """
    issues = []

    def add(pid, category, detail, severity='warning'):
        p = people_ext.get(pid, {})
        issues.append({
            'pid': pid,
            'name': p.get('name', pid),
            'gramps_id': p.get('id', pid),
            'category': category,
            'detail': detail,
            'severity': severity,
        })

    # Umbrales derivados del árbol
    p95_mother_last = (stats.get('mother_age_last', {}).get('p95') or 50)
    p95_father_last = (stats.get('father_age_last', {}).get('p95') or 70)
    p5_marriage_m = (stats.get('marriage_age_m', {}).get('p5') or 16)
    p95_marriage_m = (stats.get('marriage_age_m', {}).get('p95') or 60)
    p5_marriage_f = (stats.get('marriage_age_f', {}).get('p5') or 14)
    p95_marriage_f = (stats.get('marriage_age_f', {}).get('p95') or 55)

    ABS_MAX_MOTHER = 55
    ABS_MAX_FATHER = 80
    MIN_MARRIAGE = 12

    # --- A: Hijos problemáticos ---
    for fid, fam in families_ext.items():
        children_data = []
        for cid in fam.get('children', []):
            cp = people_ext.get(cid, {})
            cy = cp.get('birth_year') or cp.get('baptism_year')
            children_data.append((cy, cid))
        children_data.sort(key=lambda x: (x[0] is None, x[0]))

        # A1: Hermanos muy seguidos
        for i in range(1, len(children_data)):
            prev_year, prev_id = children_data[i - 1]
            curr_year, curr_id = children_data[i]
            if prev_year and curr_year:
                if curr_year == prev_year:
                    p_name = people_ext.get(prev_id, {}).get('name', prev_id)
                    # Si las notas de cualquiera de los dos confirman que son gemelos, omitir
                    twin_notes = (_person_notes(curr_id, people_ext) +
                                  _person_notes(prev_id, people_ext))
                    if _notes_mention_twins(twin_notes):
                        pass  # confirmados como gemelos en notas — no es anomalía
                    else:
                        add(curr_id, 'A1_twins',
                            f"Mismo año que {p_name} ({prev_year})", 'warning')
                elif curr_year - prev_year < 1:
                    p_name = people_ext.get(prev_id, {}).get('name', prev_id)
                    add(curr_id, 'A1_too_close',
                        f"Nacido en {curr_year}, hermano/a anterior {p_name} en {prev_year} (<9 meses)",
                        'error')

        mother_id = fam.get('wife')
        father_id = fam.get('husband')

        for cy, cid in children_data:
            if cy is None:
                continue

            # A2: Madre demasiado mayor
            if mother_id:
                m_birth = people_ext.get(mother_id, {}).get('birth_year') or \
                          people_ext.get(mother_id, {}).get('baptism_year')
                if m_birth:
                    m_age = cy - m_birth
                    if m_age > ABS_MAX_MOTHER:
                        add(cid, 'A2_mother_old',
                            f"Madre ({people_ext.get(mother_id, {}).get('name', mother_id)}) "
                            f"con {m_age} años al nacer el hijo/a (máx. absoluto: {ABS_MAX_MOTHER})",
                            'error')
                    elif m_age > p95_mother_last:
                        add(cid, 'A2_mother_old',
                            f"Madre ({people_ext.get(mother_id, {}).get('name', mother_id)}) "
                            f"con {m_age} años al nacer el hijo/a (P95 árbol: {p95_mother_last:.0f})",
                            'warning')

            # A2b: Padre demasiado mayor
            if father_id:
                f_birth = people_ext.get(father_id, {}).get('birth_year') or \
                          people_ext.get(father_id, {}).get('baptism_year')
                if f_birth:
                    f_age = cy - f_birth
                    if f_age > ABS_MAX_FATHER:
                        add(cid, 'A2_mother_old',
                            f"Padre ({people_ext.get(father_id, {}).get('name', father_id)}) "
                            f"con {f_age} años al nacer el hijo/a (máx. absoluto: {ABS_MAX_FATHER})",
                            'error')

            # A3: Hijo nacido antes que el padre/madre
            for par_id, par_label in [(mother_id, 'madre'), (father_id, 'padre')]:
                if par_id:
                    par_birth = people_ext.get(par_id, {}).get('birth_year') or \
                                people_ext.get(par_id, {}).get('baptism_year')
                    if par_birth and cy < par_birth:
                        add(cid, 'A3_child_before_parent',
                            f"Nacido en {cy}, antes que su {par_label} "
                            f"({people_ext.get(par_id, {}).get('name', par_id)}, nacido en {par_birth})",
                            'error')

    # --- B: Anomalías matrimoniales ---
    for fid, fam in families_ext.items():
        m_year = fam.get('marriage_year')
        if not m_year:
            continue

        # Notas combinadas del evento de matrimonio + ambos cónyuges, para detectar viudedad
        marriage_notes_all = (
            fam.get('marriage_notes', []) +
            _person_notes(fam.get('husband'), people_ext) +
            _person_notes(fam.get('wife'), people_ext)
        )
        is_widowed_marriage = _notes_mention_widowhood(marriage_notes_all)

        ages_by_role = {}
        for role, sex, p5_thr, p95_thr in [
            ('husband', 'M', p5_marriage_m, p95_marriage_m),
            ('wife', 'F', p5_marriage_f, p95_marriage_f),
        ]:
            pid = fam.get(role)
            if not pid:
                continue
            birth = people_ext.get(pid, {}).get('birth_year') or \
                    people_ext.get(pid, {}).get('baptism_year')
            if not birth:
                continue
            age = m_year - birth
            ages_by_role[role] = (pid, age)
            threshold_min = min(MIN_MARRIAGE, p5_thr)

            # B1: demasiado joven
            if age < threshold_min:
                add(pid, 'B1_marriage_young',
                    f"Matrimonio en {m_year} con {age} años (mínimo: {threshold_min})",
                    'error')
            elif age < p5_thr:
                add(pid, 'B1_marriage_young',
                    f"Matrimonio en {m_year} con {age} años (P5 árbol: {p5_thr:.0f})",
                    'warning')

            # B2: demasiado mayor — se omite si las notas indican viudedad
            if age > p95_thr:
                if is_widowed_marriage:
                    pass  # normal en segundas nupcias — omitido por mención a viudedad en notas
                else:
                    add(pid, 'B2_marriage_old',
                        f"Matrimonio en {m_year} con {age} años (P95 árbol: {p95_thr:.0f})",
                        'warning')

        # B3: diferencia extrema entre cónyuges
        if 'husband' in ages_by_role and 'wife' in ages_by_role:
            h_pid, h_age = ages_by_role['husband']
            w_pid, w_age = ages_by_role['wife']
            diff = abs(h_age - w_age)
            if diff > 30:
                add(h_pid, 'B3_age_gap',
                    f"Diferencia de edad con cónyuge: {diff} años "
                    f"(él: {h_age}, ella: {w_age})",
                    'warning')

    # --- C: Inconsistencias cronológicas ---
    for pid, p in people_ext.items():
        birth = p.get('birth_year')
        death = p.get('death_year')

        # C1: muerte antes que nacimiento
        if birth and death and death < birth:
            add(pid, 'C1_death_before_birth',
                f"Nacimiento: {birth}, fallecimiento: {death}",
                'error')

        # C2: fechas futuras
        for year_key, label in [
            ('birth_year', 'Nacimiento'),
            ('baptism_year', 'Bautismo'),
            ('death_year', 'Fallecimiento'),
        ]:
            year_val = p.get(year_key)
            if year_val and year_val > TODAY_YEAR:
                add(pid, 'C2_future_date',
                    f"{label}: {year_val} (posterior a {TODAY_YEAR})",
                    'error')

    for fid, fam in families_ext.items():
        m_year = fam.get('marriage_year')

        # C3: matrimonio antes del nacimiento de algún cónyuge
        if m_year:
            for role, label in [('husband', 'esposo'), ('wife', 'esposa')]:
                pid = fam.get(role)
                if pid:
                    birth = people_ext.get(pid, {}).get('birth_year') or \
                            people_ext.get(pid, {}).get('baptism_year')
                    if birth and m_year < birth:
                        add(pid, 'C3_marriage_before_birth',
                            f"Matrimonio en {m_year}, pero nacido/a en {birth}",
                            'error')

        # C4: hijo nacido tras muerte del padre
        father_id = fam.get('husband')
        if father_id:
            father_death = people_ext.get(father_id, {}).get('death_year')
            if father_death:
                for cid in fam.get('children', []):
                    cy = people_ext.get(cid, {}).get('birth_year') or \
                         people_ext.get(cid, {}).get('baptism_year')
                    if cy:
                        diff = cy - father_death
                        if diff > 1:
                            add(cid, 'C4_posthumous_child',
                                f"Nacido en {cy}, padre fallecido en {father_death} ({diff} años después)",
                                'warning')
                        elif diff == 1:
                            add(cid, 'C4_posthumous_child',
                                f"Nacido en {cy}, posiblemente póstumo (padre fallecido en {father_death})",
                                'info')

        # C5: hijo nacido antes del matrimonio
        if m_year:
            for cid in fam.get('children', []):
                cy = people_ext.get(cid, {}).get('birth_year') or \
                     people_ext.get(cid, {}).get('baptism_year')
                if cy and m_year - cy > 1:
                    add(cid, 'C5_premarital_birth',
                        f"Nacido en {cy}, matrimonio de padres en {m_year} ({m_year - cy} años antes)",
                        'info')

    # --- D: Imposibilidades biológicas ---
    # D1: eventos duplicados
    for pid, p in people_ext.items():
        event_types = [e['type'] for e in p.get('events', [])]
        for ev_type in ('birth', 'nacimiento', 'death', 'defunción', 'defuncion', 'burial'):
            count = event_types.count(ev_type)
            if count > 1:
                add(pid, 'D1_duplicate_event',
                    f"{count} eventos de tipo '{ev_type}'",
                    'error')

    # D2: circularidad en el árbol
    if G is not None:
        try:
            for cycle in nx.simple_cycles(G):
                if cycle:
                    for pid in cycle:
                        if pid in people_ext:
                            add(pid, 'D2_circular_ancestry',
                                f"Forma parte de un ciclo en el árbol genealógico "
                                f"({len(cycle)} personas involucradas)",
                                'error')
        except Exception:
            pass

    # --- E: Onomástica / santoral (orientativa — nunca error/warning) ---
    if baptism_dates:
        from modules.shared.santoral import check_name_against_santoral
        for pid, p in people_ext.items():
            gramps_id = p.get('id', pid)
            date_iso = baptism_dates.get(gramps_id)
            if not date_iso:
                continue
            result = check_name_against_santoral(p.get('name', ''), date_iso)
            if result.coincide is False:
                saints_str = ' / '.join(result.saints_of_day)
                add(pid, 'E1_no_santoral_match',
                    f"Bautizado/a el {date_iso}, cuyo santoral incluye a {saints_str}, "
                    f"sin coincidencia con el nombre de pila. Orientativo: el santoral varía "
                    f"por diócesis y época, y el nombre puede deberse a otra tradición "
                    f"(padrino/madrina, devoción familiar).",
                    'info')

    return issues


# ============================================================
# Extracción automática de fechas desde fuentes GRAMPS
# ============================================================

# Palabras clave por tipo de sacramento para reconocer títulos de libros
_SOURCE_KEYWORDS = {
    'baptism':      ['lb', 'bautis', 'bapti', 'christening', 'bautizo', 'baptizados',
                     'bautizados', 'bautizadas'],
    'marriage':     ['lm', 'matrimon', 'marriage', 'casados', 'casamiento', 'desposados'],
    'death':        ['ld', 'defunci', 'death', 'burial', 'entierro', 'óbito', 'obito',
                     'difuntos', 'finados'],
    'confirmation': ['lc', 'confirmaci', 'confirmados', 'confirmation'],
}


def _classify_source_title(title: str) -> str | None:
    """Devuelve el tipo de sacramento ('baptism', 'marriage', ...) o None si no reconoce."""
    tl = title.lower().strip()
    # Prioridad: prefijos exactos tipo "LB ", "LM " al inicio
    for stype, kws in _SOURCE_KEYWORDS.items():
        for kw in kws:
            if tl.startswith(kw) or f' {kw}' in tl or f'\t{kw}' in tl:
                return stype
    return None


def _extract_year_range_from_title(title: str) -> tuple[int | None, int | None]:
    """Extrae (año_inicio, año_fin) del título de un libro. Devuelve (None, None) si no encuentra."""
    # Busca patrones como "1583-1921", "1583 - 1921", "1583/1921"
    m = re.search(r'(\d{4})\s*[-/]\s*(\d{4})', title)
    if m:
        return int(m.group(1)), int(m.group(2))
    # Solo año de inicio
    m = re.search(r'(\d{4})', title)
    if m:
        return int(m.group(1)), None
    return None, None


def extract_dates_from_sources(content_bytes: bytes) -> tuple[dict, dict]:
    """
    Parsea las fuentes GRAMPS y devuelve:
      - dates: {place_name: {baptism, marriage, death, confirmation}} con el año más antiguo
      - parishes: {place_name: [{parish, title, type, start, end}, ...]} para mostrar info
    El formato esperado en el autor de la fuente es "Lugar - Parroquia" (o solo "Lugar").
    """
    if not content_bytes:
        return {}, {}
    if content_bytes.startswith(b'\xef\xbb\xbf'):
        content_bytes = content_bytes[3:]
    content_bytes = content_bytes.lstrip()
    try:
        root = ET.fromstring(content_bytes)
    except Exception:
        return {}, {}

    dates: dict = {}
    parishes: dict = {}

    for src in root.iter():
        if strip_ns(src.tag).lower() != 'source':
            continue
        title = author = ''
        for ch in src:
            ctag = strip_ns(ch.tag).lower()
            if ctag == 'stitle':
                title = (ch.text or '').strip()
            elif ctag == 'sauthor':
                author = (ch.text or '').strip()

        if not title or not author:
            continue

        stype = _classify_source_title(title)
        if stype is None:
            continue

        start, end = _extract_year_range_from_title(title)
        if start is None:
            continue

        # Separar lugar y parroquia del campo autor
        parts = author.split(' - ', 1)
        place = parts[0].strip()
        parish = parts[1].strip() if len(parts) > 1 else ''

        if not place:
            continue

        # Actualizar fechas mínimas por lugar
        if place not in dates:
            dates[place] = {'baptism': None, 'marriage': None, 'death': None, 'confirmation': None}
        current = dates[place][stype]
        if current is None or start < current:
            dates[place][stype] = start

        # Acumular info de parroquias
        if place not in parishes:
            parishes[place] = []
        parishes[place].append({
            'parish': parish,
            'title': title,
            'type': stype,
            'start': start,
            'end': end,
        })

    return dates, parishes


# ============================================================
# Persistencia de fechas de registros
# ============================================================

def _load_record_dates() -> dict:
    from modules.shared.json_store import read_json
    return read_json(RECORD_DATES_FILE, default={}, expected_type=dict)


def _save_record_dates(record_dates: dict):
    try:
        from modules.shared.json_store import write_json
        write_json(RECORD_DATES_FILE, record_dates)
    except Exception as e:
        st.error(f"Error guardando fechas: {e}")


def _dismissed_key(issue: dict) -> str:
    return f"{issue['pid']}|{issue['category']}|{issue['detail']}"


def _load_dismissed() -> set:
    from modules.shared.json_store import read_json
    return set(read_json(DISMISSED_FILE, default=[], expected_type=list))


def _save_dismissed(dismissed: set):
    try:
        from modules.shared.json_store import write_json
        write_json(DISMISSED_FILE, sorted(dismissed))
    except Exception as e:
        st.error(f"Error guardando descartadas: {e}")


# ============================================================
# Cache wrappers
# ============================================================

@st.cache_data(show_spinner=False, ttl=3600)
def _cached_parse_extended(content_bytes: bytes):
    return parse_gramps_extended(content_bytes)


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_extract_dates_from_sources(content_bytes: bytes):
    return extract_dates_from_sources(content_bytes)


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_stats(content_bytes: bytes):
    people_ext, families_ext = _cached_parse_extended(content_bytes)
    stats = compute_file_statistics(people_ext, families_ext)
    windowed = compute_windowed_stats(people_ext, families_ext)
    return stats, windowed


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_baptism_dates(content_bytes: bytes) -> dict:
    """{gramps_id: date_iso} de bautismos con fecha completa, para el
    cotejo con el santoral (categoría E de detect_inconsistencies).
    Cache separada de _cached_parse_extended porque requiere el GrampsDB
    completo (con date_iso por evento), no los dicts 'ext' proyectados."""
    from modules.shared.gramps_parser import parse_gramps
    from modules.shared.santoral import build_baptism_date_map
    db = parse_gramps(content_bytes)
    return build_baptism_date_map(db)


# ============================================================
# Sub-página 1: Extremos del árbol
# ============================================================

def _infer_place_from_children(lid, people_ext, families_ext):
    """
    Si el individuo no tiene lugar de nacimiento registrado, infiere el lugar más probable
    a partir del lugar de nacimiento/bautismo más frecuente entre sus hijos.
    Retorna (lugar_inferido: str | None, es_inferido: bool).
    """
    # Recopilar lugares de nacimiento/bautismo de todos los hijos
    child_places = []
    for fam in families_ext.values():
        if fam.get('husband') == lid or fam.get('wife') == lid:
            for cid in fam.get('children', []):
                cp = people_ext.get(cid, {})
                place = cp.get('birth_place') or cp.get('baptism_place')
                if place:
                    child_places.append(place)
    if not child_places:
        return None, False
    # Lugar más frecuente entre los hijos
    from collections import Counter
    most_common = Counter(child_places).most_common(1)[0][0]
    return most_common, True


def page_extremos(content_bytes):
    section_header(t("gen_ext_title"), t("gen_ext_caption"), icon=":material/vertical_align_center:", level=0)

    with st.spinner(t("gen_inc_computing")):
        if content_bytes is None:
            people_ext   = st.session_state.get("_gen_api_people_ext", {})
            families_ext = st.session_state.get("_gen_api_families_ext", {})
            stats        = compute_file_statistics(people_ext, families_ext)
            windowed_stats = compute_windowed_stats(people_ext, families_ext)
        else:
            people_ext, families_ext = _cached_parse_extended(content_bytes)
            stats, windowed_stats = _cached_stats(content_bytes)

    leaf_ids = find_leaf_individuals(people_ext, families_ext)

    leaves_with_year = [lid for lid in leaf_ids
                        if people_ext[lid].get('birth_year') or people_ext[lid].get('baptism_year')]
    leaves_with_place_direct = [lid for lid in leaf_ids
                                if people_ext[lid].get('birth_place') or people_ext[lid].get('baptism_place')]
    leaves_with_place_inferred = [lid for lid in leaf_ids
                                  if not (people_ext[lid].get('birth_place') or people_ext[lid].get('baptism_place'))
                                  and _infer_place_from_children(lid, people_ext, families_ext)[0]]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(t("gen_ext_metric_total"), len(leaf_ids))
    col2.metric(t("gen_ext_metric_with_year"), len(leaves_with_year))
    col3.metric(t("gen_ext_metric_with_place"), len(leaves_with_place_direct))
    col4.metric(t("gen_ext_metric_with_inferred_place"), len(leaves_with_place_inferred),
                help=t("gen_ext_metric_inferred_help"))

    if not leaf_ids:
        st.info(t("gen_ext_no_leaves"))
        return

    # Estadísticas de referencia
    with st.expander(t("gen_ext_stats_expander"), expanded=False):
        st.caption(t("gen_ext_stats_caption"))
        st.info(t("gen_ext_stats_legend"))
        stat_rows = []
        for stat_key, label_key in [
            ('marriage_age_m', 'gen_stat_median_marriage_age_m'),
            ('marriage_age_f', 'gen_stat_median_marriage_age_f'),
            ('parenthood_age', 'gen_stat_median_parenthood_age'),
            ('mother_age_last', 'gen_stat_p95_mother_last'),
            ('father_age_last', 'gen_stat_p95_father_last'),
            ('inter_birth', 'gen_stat_median_inter_birth'),
        ]:
            s = stats.get(stat_key, {})
            n = s.get('n', 0)
            fmt = lambda v: '—' if v is None else str(round(v, 1))
            stat_rows.append({
                'Estadística': t(label_key),
                'Mediana': fmt(s.get('median')),
                'P5': fmt(s.get('p5')),
                'P95': fmt(s.get('p95')),
                'N': n,
            })
        st.dataframe(pd.DataFrame(stat_rows), width='stretch', hide_index=True)
        st.caption(t("gen_ext_stats_usage_note"))

    # Cargar fechas guardadas
    if 'gen_record_dates' not in st.session_state:
        st.session_state['gen_record_dates'] = _load_record_dates()
    record_dates = st.session_state['gen_record_dates']

    # Construir DataFrame de hojas
    rows = []
    for lid in leaf_ids:
        p = people_ext[lid]
        birth_year = p.get('birth_year') or p.get('baptism_year')
        direct_place = p.get('birth_place') or p.get('baptism_place') or ''
        inferred_place, is_inferred = _infer_place_from_children(lid, people_ext, families_ext)
        birth_place = direct_place or (inferred_place or '')
        place_source = ('—' if not birth_place
                        else t("gen_ext_place_direct") if direct_place
                        else t("gen_ext_place_inferred"))
        sex_raw = (p.get('sex') or '').upper()
        sex_label = {'M': 'H', 'F': 'M', 'MALE': 'H', 'FEMALE': 'M'}.get(sex_raw, sex_raw or '?')

        feas = compute_feasibility(lid, people_ext, families_ext, stats, windowed_stats, record_dates)
        feas_label = {
            'possible': t("gen_ext_feasibility_possible"),
            'unlikely': t("gen_ext_feasibility_unlikely"),
            'unknown': t("gen_ext_feasibility_unknown"),
        }[feas['feasibility']]

        rd = record_dates.get(birth_place, {}) if birth_place else {}
        rows.append({
            'name': p.get('name', lid),
            'gramps_id': p.get('id', lid),
            'sex': sex_label,
            'birth_year': birth_year,
            'birth_place': birth_place,
            'place_source': place_source,
            'oldest_baptism': rd.get('baptism'),
            'oldest_confirmation': rd.get('confirmation'),
            'oldest_marriage': rd.get('marriage'),
            'oldest_death': rd.get('death'),
            'estimated_parent_birth': feas['estimated_parent_birth'],
            'feasibility': feas_label,
            '_feas_raw': feas['feasibility'],
            '_lid': lid,
        })

    df_leaves = pd.DataFrame(rows)
    # Asegurar que las columnas de años editables sean float (permite NaN, compatible con Arrow)
    for col in ('oldest_baptism', 'oldest_confirmation', 'oldest_marriage', 'oldest_death',
                'birth_year', 'estimated_parent_birth'):
        df_leaves[col] = pd.to_numeric(df_leaves[col], errors='coerce')

    section_header(t("gen_ext_table_title"), t("gen_ext_dates_format_hint"), level=2)
    st.caption(t("gen_ext_inferred_place_note"))

    # Restaurar orden de columnas si el usuario lo modificó antes de un guardado
    display_cols = list(df_leaves.drop(columns=['_feas_raw', '_lid']).columns)
    saved_col_order = st.session_state.pop('gen_leaf_editor_column_order', None)
    if saved_col_order:
        # Reordenar según el orden guardado; columnas no listadas van al final
        ordered = [c for c in saved_col_order if c in display_cols]
        remaining = [c for c in display_cols if c not in ordered]
        display_cols = ordered + remaining

    edited = st.data_editor(
        df_leaves[display_cols],
        column_config={
            'name': st.column_config.TextColumn(t("gen_ext_col_name")),
            'gramps_id': st.column_config.TextColumn(t("gen_ext_col_id")),
            'sex': st.column_config.TextColumn(t("gen_ext_col_sex")),
            'birth_year': st.column_config.NumberColumn(t("gen_ext_col_birth_year")),
            'birth_place': st.column_config.TextColumn(t("gen_ext_col_birth_place")),
            'place_source': st.column_config.TextColumn(
                t("gen_ext_col_place_source"),
                help=t("gen_ext_col_place_source_help"),
            ),
            'oldest_baptism': st.column_config.NumberColumn(
                t("gen_ext_col_oldest_baptism"),
                min_value=1000, max_value=2100, step=1,
                help=t("gen_ext_dates_col_help"),
            ),
            'oldest_confirmation': st.column_config.NumberColumn(
                t("gen_ext_col_oldest_confirmation"),
                min_value=1000, max_value=2100, step=1,
                help=t("gen_ext_dates_col_help"),
            ),
            'oldest_marriage': st.column_config.NumberColumn(
                t("gen_ext_col_oldest_marriage"),
                min_value=1000, max_value=2100, step=1,
                help=t("gen_ext_dates_col_help"),
            ),
            'oldest_death': st.column_config.NumberColumn(
                t("gen_ext_col_oldest_death"),
                min_value=1000, max_value=2100, step=1,
                help=t("gen_ext_dates_col_help"),
            ),
            'estimated_parent_birth': st.column_config.NumberColumn(t("gen_ext_estimated_parent")),
            'feasibility': st.column_config.TextColumn(t("gen_ext_col_feasibility")),
        },
        disabled=['name', 'gramps_id', 'sex', 'birth_year', 'birth_place', 'place_source',
                  'estimated_parent_birth', 'feasibility'],
        width='stretch',
        hide_index=True,
        key='gen_leaf_editor',
    )

    # --- Autocompletar fechas desde fuentes ---
    source_dates, source_parishes = _cached_extract_dates_from_sources(content_bytes)

    col_auto, col_save = st.columns([1, 1])
    with col_auto:
        if st.button(t("gen_ext_autofill_dates"), help=t("gen_ext_autofill_help")):
            filled = 0
            for place, vals in source_dates.items():
                existing = record_dates.get(place, {'baptism': None, 'confirmation': None,
                                                    'marriage': None, 'death': None})
                updated = dict(existing)
                for field in ('baptism', 'confirmation', 'marriage', 'death'):
                    if existing.get(field) is None and vals.get(field) is not None:
                        updated[field] = vals[field]
                        filled += 1
                record_dates[place] = updated
            st.session_state['gen_record_dates'] = record_dates
            st.session_state.pop('gen_leaf_editor', None)
            _save_record_dates(record_dates)
            st.success(t("gen_ext_autofill_done").format(filled))
            st.rerun()

    # --- Expander: parroquias disponibles por lugar ---
    places_in_table = {row['birth_place'] for row in rows if row.get('birth_place')}
    parishes_for_table = {p: v for p, v in source_parishes.items() if p in places_in_table}
    if parishes_for_table:
        with st.expander(t("gen_ext_parishes_expander")):
            st.caption(t("gen_ext_parishes_caption"))
            _STYPE_LABELS = {
                'baptism': t("gen_ext_col_oldest_baptism"),
                'marriage': t("gen_ext_col_oldest_marriage"),
                'death': t("gen_ext_col_oldest_death"),
                'confirmation': t("gen_ext_col_oldest_confirmation"),
            }
            par_rows = []
            for place in sorted(parishes_for_table):
                for entry in sorted(parishes_for_table[place],
                                    key=lambda e: (e['parish'], e['type'], e['start'] or 0)):
                    rng = str(entry['start']) if entry['start'] else '?'
                    if entry['end']:
                        rng += f"–{entry['end']}"
                    par_rows.append({
                        t("gen_ext_par_col_place"): place,
                        t("gen_ext_par_col_parish"): entry['parish'] or '—',
                        t("gen_ext_par_col_type"): _STYPE_LABELS.get(entry['type'], entry['type']),
                        t("gen_ext_par_col_range"): rng,
                        t("gen_ext_par_col_title"): entry['title'],
                    })
            st.dataframe(pd.DataFrame(par_rows), hide_index=True, width='stretch')

    with col_save:
        save_clicked = st.button(t("gen_ext_save_dates"), type="primary")

    if save_clicked:
        # Guardar orden de columnas actual antes de invalidar el editor
        editor_state = st.session_state.get('gen_leaf_editor', {})
        saved_column_order = None
        if isinstance(editor_state, dict):
            saved_column_order = editor_state.get('column_order')

        # Paso 1: por cada lugar, tomar el primer valor no-nulo que aparezca en cualquier fila
        # (el usuario solo rellena una fila, pero el valor aplica a todas las del mismo lugar)
        place_values: dict = {}
        for _, row in edited.iterrows():
            place = row.get('birth_place', '')
            if not place:
                continue
            if place not in place_values:
                place_values[place] = {'baptism': None, 'confirmation': None, 'marriage': None, 'death': None}
            for field in ('baptism', 'confirmation', 'marriage', 'death'):
                col = f'oldest_{field}'
                val = row.get(col)
                if pd.notna(val) and val is not None:
                    # Conservar el valor más antiguo (menor) si hay varios no-nulos
                    current = place_values[place][field]
                    new_val = int(val)
                    if current is None or new_val < current:
                        place_values[place][field] = new_val

        # Paso 2: combinar con record_dates existentes (no borrar lo ya guardado)
        for place, vals in place_values.items():
            existing = record_dates.get(place, {})
            record_dates[place] = {
                'baptism': vals['baptism'] if vals['baptism'] is not None else existing.get('baptism'),
                'confirmation': vals['confirmation'] if vals['confirmation'] is not None else existing.get('confirmation'),
                'marriage': vals['marriage'] if vals['marriage'] is not None else existing.get('marriage'),
                'death': vals['death'] if vals['death'] is not None else existing.get('death'),
            }

        st.session_state['gen_record_dates'] = record_dates
        # Invalidar la clave del editor para que se reconstruya con datos frescos, pero
        # restaurar el orden de columnas para que el usuario no pierda su ordenación.
        st.session_state.pop('gen_leaf_editor', None)
        if saved_column_order is not None:
            st.session_state['gen_leaf_editor_column_order'] = saved_column_order
        _save_record_dates(record_dates)
        st.success(t("gen_ext_saved_dates"))
        st.rerun()

    # Selector de persona de referencia para resaltar antepasados directos
    st.markdown("---")
    G = build_graph(people_ext, families_ext)
    all_people_sorted = sorted(
        people_ext.items(),
        key=lambda kv: (kv[1].get('name') or kv[0])
    )
    person_options = {pid: f"{p.get('name', pid)} ({p.get('id', pid)})"
                      for pid, p in all_people_sorted}
    ref_key = 'gen_ext_reference_person'
    saved_ref = st.session_state.get(ref_key)
    default_idx = (list(person_options.keys()).index(saved_ref)
                   if saved_ref and saved_ref in person_options else 0)
    selected_ref = st.selectbox(
        t("gen_ext_reference_person_label"),
        options=list(person_options.keys()),
        format_func=lambda pid: person_options[pid],
        index=default_idx,
        help=t("gen_ext_reference_person_help"),
        key=ref_key,
    )
    direct_ancestors: set = nx.ancestors(G, selected_ref) if selected_ref else set()
    # Añadir hermanos de cada antepasado directo (hijos de los mismos padres)
    ancestors_and_siblings: set = set(direct_ancestors)
    for anc in direct_ancestors:
        for parent in G.predecessors(anc):
            for sibling in G.successors(parent):
                if sibling != selected_ref:
                    ancestors_and_siblings.add(sibling)

    # Recalcular viabilidad con fechas actualizadas
    possible_rows = []
    dead_end_rows = []
    for i, row in df_leaves.iterrows():
        lid = row['_lid']
        feas = compute_feasibility(lid, people_ext, families_ext, stats, windowed_stats, record_dates)
        is_direct = lid in ancestors_and_siblings
        if feas['feasibility'] == 'possible':
            possible_rows.append({**row.to_dict(), '_is_direct': is_direct})
        elif feas['feasibility'] == 'unlikely':
            dead_end_rows.append({**row.to_dict(), '_is_direct': is_direct})

    SUMMARY_COLS = ['name', 'gramps_id', 'birth_year', 'birth_place',
                    'estimated_parent_birth', 'oldest_baptism']
    SUMMARY_INT_COLS = ['birth_year', 'estimated_parent_birth', 'oldest_baptism']

    def _to_summary_df(rows: list) -> pd.DataFrame:
        df = pd.DataFrame(rows)[SUMMARY_COLS + ['_is_direct']]
        for col in SUMMARY_INT_COLS:
            df[col] = pd.to_numeric(df[col], errors='coerce').astype('Int64')
        return df

    def style_direct(df: pd.DataFrame) -> pd.DataFrame:
        """Devuelve un DataFrame de estilos CSS: fondo rojo para antepasados directos."""
        styles = pd.DataFrame('', index=df.index, columns=df.columns)
        if '_is_direct' in df.columns:
            mask = df['_is_direct'].astype(bool)
            styles[mask] = 'background-color: #f28b82; color: #1a0000;'
        return styles

    st.caption(t("gen_ext_parish_records_note"))
    col_left, col_right = st.columns(2)
    with col_left:
        with card(t("gen_ext_possible_title")):
            if possible_rows:
                df_possible = _to_summary_df(possible_rows)
                st.caption(t("gen_ext_direct_ancestor_legend"))
                st.dataframe(
                    df_possible.style.apply(style_direct, axis=None)
                                     .hide(subset=['_is_direct'], axis='columns'),
                    width="stretch", hide_index=True,
                )
            else:
                st.info("—")
    with col_right:
        with card(t("gen_ext_deadend_title")):
            if dead_end_rows:
                df_dead = _to_summary_df(dead_end_rows)
                st.caption(t("gen_ext_direct_ancestor_legend"))
                st.dataframe(
                    df_dead.style.apply(style_direct, axis=None)
                                 .hide(subset=['_is_direct'], axis='columns'),
                    width="stretch", hide_index=True,
                )
            else:
                st.info("—")


# ============================================================
# Sub-página 2: Inconsistencias
# ============================================================

CATEGORY_LABELS = {
    'A1_too_close': 'gen_cat_A1_too_close',
    'A1_twins': 'gen_cat_A1_twins',
    'A2_mother_old': 'gen_cat_A2_mother_old',
    'A3_child_before_parent': 'gen_cat_A3_child_before_parent',
    'B1_marriage_young': 'gen_cat_B1_marriage_young',
    'B2_marriage_old': 'gen_cat_B2_marriage_old',
    'B3_age_gap': 'gen_cat_B3_age_gap',
    'C1_death_before_birth': 'gen_cat_C1_death_before_birth',
    'C2_future_date': 'gen_cat_C2_future_date',
    'C3_marriage_before_birth': 'gen_cat_C3_marriage_before_birth',
    'C4_posthumous_child': 'gen_cat_C4_posthumous_child',
    'C5_premarital_birth': 'gen_cat_C5_premarital_birth',
    'D1_duplicate_event': 'gen_cat_D1_duplicate_event',
    'D2_circular_ancestry': 'gen_cat_D2_circular_ancestry',
    'E1_no_santoral_match': 'gen_cat_E1_no_santoral_match',
}

GROUP_LABELS = {
    'A': 'A — Hijos problemáticos',
    'B': 'B — Anomalías matrimoniales',
    'C': 'C — Inconsistencias cronológicas',
    'D': 'D — Imposibilidades biológicas',
    'E': 'E — Onomástica (orientativo)',
}


_ISSUES_PAGE_SIZE = 50


def _render_issue_rows(rows_df: pd.DataFrame, dismissed: set, section_key: str):
    """Render a list of issues with individual dismiss/restore buttons.

    Paginado: cada fila son 6 widgets, y renderizar miles de golpe hace la página
    lentísima (y deja visible el contenido obsoleto de la subsección anterior).
    """
    total = len(rows_df)
    pages = max(1, -(-total // _ISSUES_PAGE_SIZE))
    page_key = f"_inc_page_{section_key}"
    page = min(max(int(st.session_state.get(page_key, 0)), 0), pages - 1)
    st.session_state[page_key] = page
    start = page * _ISSUES_PAGE_SIZE
    end = min(start + _ISSUES_PAGE_SIZE, total)

    if pages > 1:
        def _go(delta):
            st.session_state[page_key] = page + delta
        nav_prev, nav_info, nav_next = st.columns([1, 3, 1])
        nav_prev.button(t("gen_inc_page_prev"), key=f"{page_key}_prev_top",
                        disabled=page == 0, on_click=_go, args=(-1,))
        nav_info.caption(t("gen_inc_page_info", a=start + 1, b=end, n=total,
                           p=page + 1, pages=pages))
        nav_next.button(t("gen_inc_page_next"), key=f"{page_key}_next_top",
                        disabled=page >= pages - 1, on_click=_go, args=(1,))

    for idx, row in rows_df.iloc[start:end].iterrows():
        key = _dismissed_key(row)
        is_dismissed = key in dismissed
        cols = st.columns([3, 1, 2, 4, 1, 1])
        cols[0].write(row['name'])
        cols[1].write(row['gramps_id'])
        cols[2].write(row['category_label'])
        cols[3].write(row['detail'])
        cols[4].write(row['severity'])
        btn_label = t("gen_inc_restore") if is_dismissed else t("gen_inc_dismiss")
        btn_key = f"dismiss_{section_key}_{idx}"
        if cols[5].button(btn_label, key=btn_key):
            if is_dismissed:
                dismissed.discard(key)
            else:
                dismissed.add(key)
            _save_dismissed(dismissed)
            st.rerun()

    if pages > 1:
        nav_prev, nav_info, nav_next = st.columns([1, 3, 1])
        nav_prev.button(t("gen_inc_page_prev"), key=f"{page_key}_prev_bot",
                        disabled=page == 0, on_click=_go, args=(-1,))
        nav_next.button(t("gen_inc_page_next"), key=f"{page_key}_next_bot",
                        disabled=page >= pages - 1, on_click=_go, args=(1,))


def page_inconsistencias(content_bytes):
    section_header(t("gen_inc_title"), t("gen_inc_caption"), icon=":material/rule:", level=0)

    with st.spinner(t("gen_inc_computing")):
        if content_bytes is None:
            people_ext   = st.session_state.get("_gen_api_people_ext", {})
            families_ext = st.session_state.get("_gen_api_families_ext", {})
            stats        = compute_file_statistics(people_ext, families_ext)
            baptism_dates = {}
        else:
            people_ext, families_ext = _cached_parse_extended(content_bytes)
            stats, _ = _cached_stats(content_bytes)
            baptism_dates = _cached_baptism_dates(content_bytes)
        G = build_graph(people_ext, families_ext)
        issues = detect_inconsistencies(people_ext, families_ext, stats, G, baptism_dates)

    # Estadísticas de referencia usadas como umbrales
    with st.expander(t("gen_inc_stats_expander"), expanded=True):
        st.info(t("gen_ext_stats_legend"))
        st.caption(t("gen_inc_stats_usage_note"))
        col_m, col_f = st.columns(2)
        with col_m:
            st.markdown(f"**{t('gen_inc_stats_men')}**")
            ma_m = stats.get('marriage_age_m', {})
            st.markdown(f"- {t('gen_inc_stat_marriage_age')}: mediana **{ma_m.get('median', '—')}**, "
                        f"P5 {ma_m.get('p5', '—')}, P95 {ma_m.get('p95', '—')} "
                        f"(n={ma_m.get('n', 0)})")
            pa = stats.get('parenthood_age', {})
            st.markdown(f"- {t('gen_inc_stat_first_child')}: mediana **{pa.get('median', '—')}** (n={pa.get('n', 0)})")
            fal = stats.get('father_age_last', {})
            st.markdown(f"- {t('gen_inc_stat_last_child')}: P95 **{fal.get('p95', '—')}** (n={fal.get('n', 0)})")
        with col_f:
            st.markdown(f"**{t('gen_inc_stats_women')}**")
            ma_f = stats.get('marriage_age_f', {})
            st.markdown(f"- {t('gen_inc_stat_marriage_age')}: mediana **{ma_f.get('median', '—')}**, "
                        f"P5 {ma_f.get('p5', '—')}, P95 {ma_f.get('p95', '—')} "
                        f"(n={ma_f.get('n', 0)})")
            mal = stats.get('mother_age_last', {})
            st.markdown(f"- {t('gen_inc_stat_last_child')}: P95 **{mal.get('p95', '—')}** (n={mal.get('n', 0)})")
            ib = stats.get('inter_birth', {})
            st.markdown(f"- {t('gen_inc_stat_inter_birth')}: mediana **{ib.get('median', '—')} {t('gen_inc_stat_months')}** "
                        f"(n={ib.get('n', 0)})")

    if not issues:
        st.success(t("gen_inc_no_issues"))
        return

    dismissed = _load_dismissed()

    df_issues = pd.DataFrame(issues)
    df_issues['category_label'] = df_issues['category'].map(
        lambda c: t(CATEGORY_LABELS.get(c, c))
    )
    df_issues['_key'] = df_issues.apply(_dismissed_key, axis=1)
    df_issues['_dismissed'] = df_issues['_key'].isin(dismissed)

    df_active = df_issues[~df_issues['_dismissed']]
    df_dismissed = df_issues[df_issues['_dismissed']]

    # Métricas (solo sobre activas)
    n_errors = (df_active['severity'] == 'error').sum()
    n_warnings = (df_active['severity'] == 'warning').sum()
    n_info = (df_active['severity'] == 'info').sum()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(t("gen_inc_metric_errors"), n_errors)
    m2.metric(t("gen_inc_metric_warnings"), n_warnings)
    m3.metric(t("gen_inc_metric_info"), n_info)
    m4.metric(t("gen_inc_metric_dismissed"), len(df_dismissed))

    # Filtros
    all_severities = ['error', 'warning', 'info']
    all_categories = sorted(df_active['category_label'].unique()) if not df_active.empty else []
    cf1, cf2 = st.columns(2)
    severity_filter = cf1.multiselect(
        t("gen_inc_filter_severity"), all_severities, default=['error', 'warning']
    )
    category_filter = cf2.multiselect(
        t("gen_inc_filter_category"), all_categories, default=[]
    )

    filtered = df_active[df_active['severity'].isin(severity_filter)]
    if category_filter:
        filtered = filtered[filtered['category_label'].isin(category_filter)]

    if filtered.empty:
        st.info(t("gen_inc_no_issues"))
    else:
        header_cols = st.columns([3, 1, 2, 4, 1, 1])
        header_cols[0].markdown(f"**{t('gen_inc_col_name')}**")
        header_cols[1].markdown(f"**{t('gen_inc_col_id')}**")
        header_cols[2].markdown(f"**{t('gen_inc_col_category')}**")
        header_cols[3].markdown(f"**{t('gen_inc_col_detail')}**")
        header_cols[4].markdown(f"**{t('gen_inc_col_severity')}**")
        header_cols[5].markdown(f"**{t('gen_inc_col_action')}**")
        _render_issue_rows(filtered, dismissed, "main")

    # Secciones por grupo
    st.markdown("---")
    for group_prefix, group_label in GROUP_LABELS.items():
        group_df = df_active[df_active['category'].str.startswith(group_prefix)]
        if group_df.empty:
            continue
        with st.expander(f"{group_label} ({len(group_df)})", expanded=False):
            header_cols = st.columns([3, 1, 2, 4, 1, 1])
            header_cols[0].markdown(f"**{t('gen_inc_col_name')}**")
            header_cols[1].markdown(f"**{t('gen_inc_col_id')}**")
            header_cols[2].markdown(f"**{t('gen_inc_col_category')}**")
            header_cols[3].markdown(f"**{t('gen_inc_col_detail')}**")
            header_cols[4].markdown(f"**{t('gen_inc_col_severity')}**")
            header_cols[5].markdown(f"**{t('gen_inc_col_action')}**")
            _render_issue_rows(group_df, dismissed, f"group_{group_prefix}")

    # Descartadas
    if not df_dismissed.empty:
        st.markdown("---")
        with st.expander(f"{t('gen_inc_dismissed_section')} ({len(df_dismissed)})", expanded=False):
            st.caption(t("gen_inc_dismissed_caption"))
            header_cols = st.columns([3, 1, 2, 4, 1, 1])
            header_cols[0].markdown(f"**{t('gen_inc_col_name')}**")
            header_cols[1].markdown(f"**{t('gen_inc_col_id')}**")
            header_cols[2].markdown(f"**{t('gen_inc_col_category')}**")
            header_cols[3].markdown(f"**{t('gen_inc_col_detail')}**")
            header_cols[4].markdown(f"**{t('gen_inc_col_severity')}**")
            header_cols[5].markdown(f"**{t('gen_inc_col_action')}**")
            _render_issue_rows(df_dismissed, dismissed, "dismissed")
            if st.button(t("gen_inc_restore_all"), key="restore_all"):
                keys_to_restore = set(df_dismissed['_key'].tolist())
                dismissed -= keys_to_restore
                _save_dismissed(dismissed)
                st.rerun()

    # Export CSV
    csv_buf = StringIO()
    df_active[['name', 'gramps_id', 'category_label', 'detail', 'severity']].to_csv(
        csv_buf, index=False
    )
    st.download_button(
        label=t("gen_inc_export_csv"),
        data=csv_buf.getvalue().encode('utf-8'),
        file_name="inconsistencias.csv",
        mime="text/csv",
    )


# ============================================================
# Contexto histórico
# ============================================================

def _load_historical_data() -> dict:
    """Carga todos los JSON de eventos históricos del directorio HISTORICAL_DIR."""
    HISTORICAL_DIR.mkdir(parents=True, exist_ok=True)
    data = {}
    for p in HISTORICAL_DIR.glob("*.json"):
        try:
            with open(p, encoding="utf-8") as f:
                obj = json.load(f)
            place = obj.get("place", "")
            events = obj.get("events", [])
            if place and isinstance(events, list):
                data[place] = events
        except Exception:
            pass
    return data


def _extract_places_from_tree(people_ext: dict, families_ext: dict) -> set:
    """Extrae el conjunto de municipios presentes en el árbol (eventos de personas y familias)."""
    places = set()
    for p in people_ext.values():
        for ev in p.get("events", []):
            if ev.get("place"):
                places.add(ev["place"].strip())
    for fam in families_ext.values():
        if fam.get("marriage_place"):
            places.add(fam["marriage_place"].strip())
    return places


def _get_person_places(pid: str, people_ext: dict, families_ext: dict) -> list:
    """Devuelve la lista de municipios asociados a un individuo (sus eventos + matrimonios como padre/madre)."""
    places = []
    seen = set()
    p = people_ext.get(pid, {})
    for ev in p.get("events", []):
        pl = (ev.get("place") or "").strip()
        if pl and pl not in seen:
            places.append(pl)
            seen.add(pl)
    for fam in families_ext.values():
        if fam.get("husband") == pid or fam.get("wife") == pid:
            mp = (fam.get("marriage_place") or "").strip()
            if mp and mp not in seen:
                places.append(mp)
                seen.add(mp)
    return places


def _get_family_places(fid: str, families_ext: dict, people_ext: dict) -> list:
    """Devuelve la lista de municipios asociados a una familia."""
    fam = families_ext.get(fid, {})
    places = []
    seen = set()

    mp = (fam.get("marriage_place") or "").strip()
    if mp:
        places.append(mp)
        seen.add(mp)

    for role in ["husband", "wife"]:
        pid = fam.get(role)
        if pid:
            for ev in people_ext.get(pid, {}).get("events", []):
                pl = (ev.get("place") or "").strip()
                if pl and pl not in seen:
                    places.append(pl)
                    seen.add(pl)

    for cid in fam.get("children", []):
        for ev in people_ext.get(cid, {}).get("events", []):
            pl = (ev.get("place") or "").strip()
            if pl and pl not in seen:
                places.append(pl)
                seen.add(pl)
    return places


def _build_personal_events_person(pid: str, people_ext: dict, families_ext: dict) -> list:
    """
    Construye la lista de eventos personales de un individuo para la línea de tiempo.
    Cada entrada: {year, month, description, kind='personal', place}
    """
    lang = get_lang()
    p = people_ext.get(pid, {})
    name = p.get("name", pid)
    evs = []

    BAPTISM_TYPES = {'baptism', 'christening', 'christen', 'bautismo', 'bautizo',
                     'christened', 'baptized', 'baptised'}
    DEATH_TYPES = {'death', 'burial', 'cremation', 'entierro', 'defunción',
                   'defuncion', 'óbito', 'obito'}
    BIRTH_TYPES = {'birth', 'nacimiento'}
    MARRIAGE_TYPES = {'marriage', 'matrimonio', 'casamiento', 'married'}

    for ev in p.get("events", []):
        year = ev.get("year")
        if not year:
            continue
        ev_type = (ev.get("type") or "").lower()
        place = (ev.get("place") or "").strip()

        if ev_type in BIRTH_TYPES:
            desc = t("gen_ctx_birth_label")
        elif ev_type in BAPTISM_TYPES:
            desc = t("gen_ctx_baptism_label")
        elif ev_type in DEATH_TYPES:
            desc = t("gen_ctx_death_label")
        elif ev_type in MARRIAGE_TYPES:
            desc = t("gen_ctx_marriage_label")
        else:
            desc = t("gen_ctx_other_event_label", type=ev_type) if ev_type else t("gen_ctx_other_event_label", type="—")

        evs.append({"year": year, "month": None, "description": desc,
                    "kind": "personal", "place": place})

    # Nacimientos de hijos
    for fam in families_ext.values():
        if fam.get("husband") == pid or fam.get("wife") == pid:
            for cid in fam.get("children", []):
                child = people_ext.get(cid, {})
                child_year = child.get("birth_year") or child.get("baptism_year")
                child_name = child.get("name", cid)
                child_place = child.get("birth_place") or child.get("baptism_place") or ""
                if child_year:
                    evs.append({"year": child_year, "month": None,
                                "description": t("gen_ctx_child_birth_label", name=child_name),
                                "kind": "personal", "place": child_place})

    return evs


def _build_personal_events_family(fid: str, families_ext: dict, people_ext: dict) -> list:
    """Construye la lista de eventos personales de una familia para la línea de tiempo."""
    fam = families_ext.get(fid, {})
    evs = []

    BAPTISM_TYPES = {'baptism', 'christening', 'christen', 'bautismo', 'bautizo',
                     'christened', 'baptized', 'baptised'}
    DEATH_TYPES = {'death', 'burial', 'cremation', 'entierro', 'defunción',
                   'defuncion', 'óbito', 'obito'}
    BIRTH_TYPES = {'birth', 'nacimiento'}
    MARRIAGE_TYPES = {'marriage', 'matrimonio', 'casamiento', 'married'}

    for role in ["husband", "wife"]:
        pid = fam.get(role)
        if not pid:
            continue
        p = people_ext.get(pid, {})
        pname = p.get("name", pid)
        for ev in p.get("events", []):
            year = ev.get("year")
            if not year:
                continue
            ev_type = (ev.get("type") or "").lower()
            place = (ev.get("place") or "").strip()
            if ev_type in BIRTH_TYPES:
                desc = f"{pname}: {t('gen_ctx_birth_label')}"
            elif ev_type in BAPTISM_TYPES:
                desc = f"{pname}: {t('gen_ctx_baptism_label')}"
            elif ev_type in DEATH_TYPES:
                desc = f"{pname}: {t('gen_ctx_death_label')}"
            elif ev_type in MARRIAGE_TYPES:
                desc = f"{pname}: {t('gen_ctx_marriage_label')}"
            else:
                desc = f"{pname}: {t('gen_ctx_other_event_label', type=ev_type or '—')}"
            evs.append({"year": year, "month": None, "description": desc,
                        "kind": "personal", "place": place})

    # Nacimientos de hijos
    for cid in fam.get("children", []):
        child = people_ext.get(cid, {})
        child_year = child.get("birth_year") or child.get("baptism_year")
        child_name = child.get("name", cid)
        child_place = child.get("birth_place") or child.get("baptism_place") or ""
        if child_year:
            evs.append({"year": child_year, "month": None,
                        "description": t("gen_ctx_child_birth_label", name=child_name),
                        "kind": "personal", "place": child_place})

    return evs


def _build_timeline(personal_events: list, linked_places: list, historical_data: dict,
                    ref_birth_year: int | None) -> list:
    """
    Combina eventos personales e históricos en una lista cronológica.
    Los eventos históricos se filtran para mostrar solo desde 10 años antes del
    nacimiento/primer evento personal hasta el último evento personal.
    Para cada evento histórico añade la edad aproximada si hay año de nacimiento.
    """
    rows = []

    personal_years = [ev["year"] for ev in personal_events if ev.get("year")]
    first_personal_year = min(personal_years) if personal_years else None
    last_personal_year = max(personal_years) if personal_years else None

    # Año de inicio del filtro: 10 años antes del nacimiento (o primer evento personal)
    anchor_year = ref_birth_year or first_personal_year
    year_from = (anchor_year - 10) if anchor_year else None

    for ev in personal_events:
        rows.append({
            "year": ev["year"],
            "month": ev.get("month"),
            "kind": "personal",
            "place": ev.get("place", ""),
            "description": ev["description"],
            "age": None,
        })

    for place in linked_places:
        hist_events = historical_data.get(place, [])
        for hev in hist_events:
            year = hev.get("year")
            if not year:
                continue
            if year_from is not None and year < year_from:
                continue
            if last_personal_year is not None and year > last_personal_year:
                continue
            age = None
            if ref_birth_year and year >= ref_birth_year:
                age = year - ref_birth_year
            rows.append({
                "year": year,
                "month": hev.get("month"),
                "kind": "historical",
                "place": place,
                "description": hev.get("description", ""),
                "age": age,
            })

    rows.sort(key=lambda r: (r["year"], 0 if r["month"] is None else r["month"],
                              0 if r["kind"] == "personal" else 1))
    return rows


def _render_timeline_rows(rows: list):
    """Renderiza la línea de tiempo intercalada en Streamlit."""
    if not rows:
        st.info(t("gen_ctx_no_result"))
        return

    for row in rows:
        year = row["year"]
        month = row["month"]
        kind = row["kind"]
        place = row["place"]
        desc = row["description"]
        age = row["age"]

        year_str = f"{month:02d}/{year}" if month else str(year)

        if kind == "personal":
            icon = "🔵"
            place_str = f" — *{place}*" if place else ""
            st.markdown(f"**{year_str}** {icon} {desc}{place_str}")
        else:
            icon = "📜"
            age_str = ""
            if age is not None:
                age_str = f" *{t('gen_ctx_age_note', age=age)}*"
            place_str = f" — *{place}*" if place else ""
            st.markdown(f"**{year_str}** {icon} {desc}{place_str}{age_str}")


_CTX_HIST_SYSTEM_PROMPT = (
    "Eres un historiador y genealogista experto. Se te proporcionan fragmentos de documentos "
    "históricos sobre municipios y un resumen de eventos personales de un individuo o familia. "
    "Redacta un relato histórico coherente que contextualice su vida dentro del marco histórico "
    "local. Cita fechas, lugares y hechos específicos de los documentos. "
    "No inventes datos. Si los documentos no contienen información relevante, indícalo."
)


def _build_ctx_hist_question(
    name_or_label: str,
    personal_events: list,
    linked_places: list,
) -> str:
    parts = [f"Persona/familia: {name_or_label}."]
    if linked_places:
        parts.append(f"Lugares vinculados: {', '.join(linked_places[:6])}.")
    ev_lines = []
    for ev in personal_events[:12]:
        year = ev.get("year") or "?"
        desc = ev.get("description") or ev.get("type") or ""
        place = ev.get("place") or ""
        ev_lines.append(f"{year} — {desc}{(' (' + place + ')') if place else ''}")
    if ev_lines:
        parts.append("Eventos vitales: " + "; ".join(ev_lines) + ".")
    parts.append(
        "Redacta un relato histórico contextualizado de la vida de esta persona o familia, "
        "integrando los eventos históricos de los documentos disponibles sobre esos lugares y época."
    )
    return "\n".join(parts)


def _render_ai_ctx_historico(
    name_or_label: str,
    personal_events: list,
    linked_places: list,
    content_bytes: bytes,
    selection_id: str,
) -> None:
    with st.expander(t("ai_ctx_expander_label"), expanded=False):
        pdf_uploads = st.file_uploader(
            t("ai_ctx_pdf_upload_label"),
            type=["pdf", "txt"],
            accept_multiple_files=True,
            key="ctx_hist_pdf_uploads",
        )
        st.caption(t("ai_ctx_index_note"))
        rag_docs = st.session_state.get("rag_doc_uploads") or []
        all_uploads = list(pdf_uploads or []) + [d for d in rag_docs if d.name not in {f.name for f in (pdf_uploads or [])}]
        pdf_names_hash = hashlib.md5("_".join(sorted(f.name for f in all_uploads)).encode()).hexdigest()[:8]
        cache_key = f"ctx_hist_ai_answer_{selection_id}_{pdf_names_hash}"

        if st.button(t("ai_ctx_generate_btn"), key=f"ctx_hist_ai_btn_{selection_id}"):
            question = _build_ctx_hist_question(name_or_label, personal_events, linked_places)
            with st.spinner(t("ai_ctx_thinking")):
                from modules.rag_assistant.app import answer_oneshot
                answer, error = answer_oneshot(question, content_bytes, all_uploads or None, _CTX_HIST_SYSTEM_PROMPT)
            if answer:
                st.session_state[cache_key] = answer
            else:
                st.warning(error or t("ai_ctx_no_index"))

        cached = st.session_state.get(cache_key)
        if cached:
            st.markdown(cached)


def page_contexto_historico(content_bytes):
    section_header(t("gen_ctx_title"), t("gen_ctx_caption"), icon=":material/history_edu:", level=0)

    with st.spinner(t("gen_inc_computing")):
        if content_bytes is None:
            people_ext   = st.session_state.get("_gen_api_people_ext", {})
            families_ext = st.session_state.get("_gen_api_families_ext", {})
        else:
            people_ext, families_ext = _cached_parse_extended(content_bytes)

    historical_data = _load_historical_data()
    tree_places = _extract_places_from_tree(people_ext, families_ext)

    tab_upload, tab_timeline = st.tabs([t("gen_ctx_tab_upload"), t("gen_ctx_tab_timeline")])

    # ── Pestaña 1: Gestión de lugares ──────────────────────────────────────
    with tab_upload:
        section_header(t("gen_ctx_places_header"), t("gen_ctx_places_caption"), level=2)

        with st.expander(t("gen_ctx_json_format_title"), expanded=False):
            st.markdown(t("gen_ctx_json_format_body"))

        uploaded_json = st.file_uploader(
            t("gen_ctx_upload_label"),
            type=["json"],
            key="gen_ctx_json_uploader",
            help=t("gen_ctx_upload_help"),
        )

        if uploaded_json:
            try:
                raw = json.loads(uploaded_json.read().decode("utf-8"))
                place_name = (raw.get("place") or "").strip()
                events_list = raw.get("events")
                if not place_name or not isinstance(events_list, list):
                    st.error(t("gen_ctx_upload_error_format"))
                elif len(events_list) == 0:
                    st.error(t("gen_ctx_upload_error_events"))
                else:
                    HISTORICAL_DIR.mkdir(parents=True, exist_ok=True)
                    safe_name = re.sub(r'[^\w\-.]', '_', place_name)
                    dest = HISTORICAL_DIR / f"{safe_name}.json"
                    # Fusionar con eventos existentes, evitando duplicados
                    existing_events = historical_data.get(place_name, [])
                    existing_keys = {
                        (e.get("year"), (e.get("description") or "").strip())
                        for e in existing_events
                    }
                    new_events = [
                        e for e in events_list
                        if (e.get("year"), (e.get("description") or "").strip()) not in existing_keys
                    ]
                    merged = existing_events + new_events
                    merged.sort(key=lambda e: (e.get("year") or 0, e.get("month") or 0))
                    from modules.shared.json_store import write_json
                    write_json(dest, {"place": place_name, "events": merged})
                    historical_data = _load_historical_data()
                    st.success(t("gen_ctx_upload_success", place=place_name, n=len(merged)))
            except Exception as e:
                st.error(t("gen_ctx_upload_error", e=e))

        st.markdown("---")

        if not tree_places:
            st.info(t("gen_ctx_no_places"))
        else:
            rows_table = []
            for place in sorted(tree_places):
                n_events = len(historical_data.get(place, []))
                rows_table.append({"place": place, "n_events": n_events})

            col_place, col_events, col_action = st.columns([3, 1, 1])
            col_place.markdown(f"**{t('gen_ctx_place_col_name')}**")
            col_events.markdown(f"**{t('gen_ctx_place_col_events')}**")
            col_action.markdown(f"**{t('gen_ctx_place_col_action')}**")

            for row in rows_table:
                c1, c2, c3 = st.columns([3, 1, 1])
                c1.write(row["place"])
                c2.write(str(row["n_events"]) if row["n_events"] > 0 else "—")
                if row["n_events"] > 0:
                    if c3.button(t("gen_ctx_delete_btn"),
                                 key=f"del_hist_{row['place']}"):
                        safe_name = re.sub(r'[^\w\-.]', '_', row["place"])
                        dest = HISTORICAL_DIR / f"{safe_name}.json"
                        if dest.exists():
                            dest.unlink()
                        historical_data = _load_historical_data()
                        st.success(t("gen_ctx_delete_success", place=row["place"]))
                        st.rerun()

    # ── Pestaña 2: Línea de tiempo ─────────────────────────────────────────
    with tab_timeline:
        if not historical_data:
            st.info(t("gen_ctx_no_historical"))
            return

        search_type = st.radio(
            t("gen_ctx_select_type"),
            [t("gen_ctx_type_person"), t("gen_ctx_type_family")],
            horizontal=True,
            key="gen_ctx_search_type",
        )

        if search_type == t("gen_ctx_type_person"):
            person_options = {
                pid: f"{p['name']} ({p.get('birth_year') or '?'})"
                for pid, p in sorted(people_ext.items(), key=lambda x: x[1].get("name", ""))
            }
            selected_pid = st.selectbox(
                t("gen_ctx_select_person"),
                options=list(person_options.keys()),
                format_func=lambda pid: person_options[pid],
                key="gen_ctx_person_sel",
            )

            if selected_pid:
                p = people_ext[selected_pid]
                name = p.get("name", selected_pid)
                ref_birth_year = p.get("birth_year") or p.get("baptism_year")

                if not ref_birth_year:
                    st.warning(t("gen_ctx_no_birth_year"))

                linked_places = [pl for pl in _get_person_places(selected_pid, people_ext, families_ext)
                                 if pl in historical_data]

                st.caption(t("gen_ctx_places_lived",
                              places=", ".join(linked_places) if linked_places else "—"))

                if not linked_places:
                    st.info(t("gen_ctx_no_linked_places"))
                    return

                personal_events = _build_personal_events_person(selected_pid, people_ext, families_ext)
                rows = _build_timeline(personal_events, linked_places, historical_data, ref_birth_year)

                with card(t("gen_ctx_timeline_header", name=name), f"{t('gen_ctx_legend_personal')}   {t('gen_ctx_legend_historical')}"):
                    _render_timeline_rows(rows)

                    if rows:
                        df_exp = pd.DataFrame([
                            {
                                t("gen_ctx_col_year"): r["year"],
                                t("gen_ctx_col_type"): t("gen_ctx_event_personal") if r["kind"] == "personal" else t("gen_ctx_event_historical"),
                                t("gen_ctx_col_place"): r["place"],
                                t("gen_ctx_col_description"): r["description"],
                            }
                            for r in rows
                        ])
                        st.download_button(
                            t("gen_ctx_export_csv"),
                            data=df_exp.to_csv(index=False).encode("utf-8"),
                            file_name=f"contexto_{name.replace(' ', '_')}.csv",
                            mime="text/csv",
                        )

                    _render_ai_ctx_historico(name, personal_events, linked_places, content_bytes, selected_pid)

        else:  # Familia
            def _family_label(fid):
                fam = families_ext.get(fid, {})
                h = people_ext.get(fam.get("husband") or "", {}).get("name", "")
                w = people_ext.get(fam.get("wife") or "", {}).get("name", "")
                my = fam.get("marriage_year") or "?"
                if h and w:
                    return f"{t('gen_ctx_family_label', husband=h, wife=w)} ({my})"
                return f"{t('gen_ctx_family_label_one', name=h or w or fid)} ({my})"

            fam_options = {
                fid: _family_label(fid)
                for fid in sorted(families_ext.keys(),
                                  key=lambda fid: _family_label(fid))
            }
            selected_fid = st.selectbox(
                t("gen_ctx_select_family"),
                options=list(fam_options.keys()),
                format_func=lambda fid: fam_options[fid],
                key="gen_ctx_family_sel",
            )

            if selected_fid:
                fam = families_ext[selected_fid]
                label = _family_label(selected_fid)

                husband_pid = fam.get("husband")
                wife_pid = fam.get("wife")
                ref_birth_year = None
                if husband_pid:
                    hp = people_ext.get(husband_pid, {})
                    ref_birth_year = hp.get("birth_year") or hp.get("baptism_year")

                linked_places = [pl for pl in _get_family_places(selected_fid, families_ext, people_ext)
                                 if pl in historical_data]

                st.caption(t("gen_ctx_places_lived",
                              places=", ".join(linked_places) if linked_places else "—"))

                if not linked_places:
                    st.info(t("gen_ctx_no_linked_places"))
                    return

                personal_events = _build_personal_events_family(selected_fid, families_ext, people_ext)
                rows = _build_timeline(personal_events, linked_places, historical_data, ref_birth_year)

                with card(t("gen_ctx_timeline_header", name=label), f"{t('gen_ctx_legend_personal')}   {t('gen_ctx_legend_historical')}"):
                    _render_timeline_rows(rows)

                    if rows:
                        df_exp = pd.DataFrame([
                            {
                                t("gen_ctx_col_year"): r["year"],
                                t("gen_ctx_col_type"): t("gen_ctx_event_personal") if r["kind"] == "personal" else t("gen_ctx_event_historical"),
                                t("gen_ctx_col_place"): r["place"],
                                t("gen_ctx_col_description"): r["description"],
                            }
                            for r in rows
                        ])
                        st.download_button(
                            t("gen_ctx_export_csv"),
                            data=df_exp.to_csv(index=False).encode("utf-8"),
                            file_name=f"contexto_{label.replace(' ', '_')}.csv",
                            mime="text/csv",
                        )

                    _render_ai_ctx_historico(label, personal_events, linked_places, content_bytes, selected_fid)


# ============================================================
# Identificación de candidatos — utilidades
# ============================================================

try:
    from rapidfuzz import fuzz as _rfuzz
    _CAND_HAS_RF = True
except ImportError:
    _CAND_HAS_RF = False

# _haversine_km y _norm_name → modules.shared.utils (importados al inicio del módulo)

import uuid as _uuid_lib


def _parse_cand_extra(content_bytes: bytes):
    """
    Parse GRAMPS XML to extract data needed by the candidate identification page.
    Returns:
        person_names:   {handle -> name_str}
        place_coords:   {place_name -> (lat, lon)}
        witness_per_ev: {event_handle -> [name_str, ...]}
        fam_mar_ev:     {family_id -> marriage_event_handle}
    """
    if content_bytes.startswith(b'\xef\xbb\xbf'):
        content_bytes = content_bytes[3:]
    content_bytes = content_bytes.lstrip()
    try:
        root = ET.fromstring(content_bytes)
    except Exception:
        return {}, {}, {}, {}

    MARRIAGE_TYPES = {'marriage', 'matrimonio', 'casamiento', 'married'}

    # Places
    place_coords = {}
    for pl in root.iter():
        if strip_ns(pl.tag).lower() != 'placeobj':
            continue
        pname = plat = plon = None
        for c in pl:
            ct = strip_ns(c.tag).lower()
            if ct in ('pname', 'ptitle', 'title', 'name'):
                pname = c.get('value') or (c.text.strip() if c.text else None)
            elif ct == 'coord':
                try:
                    plat = float(c.get('lat') or '')
                except (TypeError, ValueError):
                    pass
                try:
                    plon = float(c.get('long') or c.get('lon') or '')
                except (TypeError, ValueError):
                    pass
        if pname and plat is not None and plon is not None:
            place_coords[pname] = (plat, plon)

    # Notes
    notes = {}
    for note in root.iter():
        if strip_ns(note.tag).lower() != 'note':
            continue
        nh = note.get('handle') or note.get('id')
        if not nh:
            continue
        txt = ''
        for c in note.iter():
            if strip_ns(c.tag).lower() == 'text' and c.text:
                txt = c.text.strip()
                break
        if not txt and note.text:
            txt = note.text.strip()
        notes[nh] = txt

    # Events: type + attribute/note witnesses
    ev_types = {}
    ev_attr_witnesses = defaultdict(list)
    for ev in root.iter():
        if strip_ns(ev.tag).lower() != 'event':
            continue
        eh = ev.get('handle') or ev.get('id')
        if not eh:
            continue
        ev_type = ''
        for c in ev:
            ct = strip_ns(c.tag).lower()
            if ct == 'type':
                ev_type = (c.text or '').strip().lower()
            elif ct == 'attribute':
                at = (c.get('type') or '').lower()
                if 'witness' in at or 'testigo' in at:
                    v = (c.get('value') or '').strip()
                    if v:
                        ev_attr_witnesses[eh].append(v)
            elif ct == 'noteref':
                nh = c.get('hlink') or c.get('handle')
                if nh and nh in notes:
                    for pat in [r'testigos?:\s*([^\n;]+)', r'witnesses?:\s*([^\n;]+)']:
                        for m in re.finditer(pat, notes[nh], re.IGNORECASE):
                            for part in re.split(r'[,;]', m.group(1)):
                                part = part.strip()
                                if part:
                                    ev_attr_witnesses[eh].append(part)
        ev_types[eh] = ev_type

    # Persons: names (first pass) and witness eventrefs (second pass)
    person_names = {}
    person_witness_evs = defaultdict(list)  # {handle -> [event_handle]}
    for p in root.iter():
        if strip_ns(p.tag).lower() != 'person':
            continue
        ph = p.get('handle')
        if not ph:
            continue
        pname = ''
        for c in p:
            ct = strip_ns(c.tag).lower()
            if ct == 'name':
                first = sur = ''
                for nc in c:
                    nt = strip_ns(nc.tag).lower()
                    if nt in ('first', 'firstname'):
                        first = (nc.text or '').strip()
                    elif nt in ('surname', 'last', 'lastname'):
                        sur = (nc.text or '').strip()
                pname = f"{first} {sur}".strip()
                if not pname and c.text:
                    pname = c.text.strip()
            elif ct == 'eventref':
                role = (c.get('role') or '').lower()
                eh = c.get('hlink') or c.get('handle') or ''
                if eh and ('witness' in role or 'testigo' in role):
                    person_witness_evs[ph].append(eh)
        if pname:
            person_names[ph] = pname

    witness_per_ev = defaultdict(list)
    for ph, ev_list in person_witness_evs.items():
        pname = person_names.get(ph, '')
        if not pname:
            continue
        for eh in ev_list:
            witness_per_ev[eh].append(pname)
    for eh, names in ev_attr_witnesses.items():
        witness_per_ev[eh].extend(names)
    witness_per_ev = dict(witness_per_ev)

    # Family → marriage event handle
    fam_mar_ev = {}
    for f in root.iter():
        if strip_ns(f.tag).lower() != 'family':
            continue
        fid = f.get('id') or f.get('handle')
        if not fid:
            continue
        for c in f:
            if strip_ns(c.tag).lower() == 'eventref':
                eh = c.get('hlink') or c.get('handle') or ''
                if eh and ev_types.get(eh, '') in MARRIAGE_TYPES:
                    fam_mar_ev[fid] = eh
                    break

    return person_names, place_coords, witness_per_ev, fam_mar_ev


def _compute_typical_marriage_age(people_ext, families_ext, target_year, target_lat, target_lon):
    """Compute typical marriage age from GRAMPS tree data near target_year/location.
    Returns {sex: (mean, std, n, window_yrs_used)} for 'M' and 'F'."""
    defaults = {"M": (26.0, 6.0, 0, None), "F": (22.0, 5.0, 0, None)}
    if not families_ext or not people_ext or not target_year:
        return defaults

    for window_yrs in [30, 60, 120]:
        ages_m, ages_f = [], []
        for fam in families_ext.values():
            my = fam.get("marriage_year")
            if not my or abs(my - target_year) > window_yrs:
                continue
            for sex, pid_key in [("M", "husband"), ("F", "wife")]:
                pid = fam.get(pid_key)
                if not pid:
                    continue
                person = people_ext.get(pid, {})
                by = person.get("birth_year") or person.get("baptism_year")
                if not by:
                    continue
                age = my - by
                if 10 <= age <= 70:
                    (ages_m if sex == "M" else ages_f).append(age)

        result = {}
        for sex, ages in [("M", ages_m), ("F", ages_f)]:
            if len(ages) >= 5:
                mean_a = statistics.mean(ages)
                std_a = statistics.stdev(ages) if len(ages) > 1 else 5.0
                result[sex] = (mean_a, std_a, len(ages), window_yrs)
            else:
                result[sex] = defaults[sex]

        if result.get("M", (0, 0, 0, None))[2] >= 5 or result.get("F", (0, 0, 0, None))[2] >= 5:
            for sex in ("M", "F"):
                if sex not in result:
                    result[sex] = defaults[sex]
            return result

    return defaults


_HYPERFREQUENT_ES = frozenset({
    'garcia', 'lopez', 'martinez', 'fernandez', 'gonzalez', 'rodriguez',
    'sanchez', 'perez', 'gomez', 'martin', 'jimenez', 'ruiz', 'hernandez',
    'diaz', 'moreno', 'alvarez', 'munoz', 'romero', 'molina', 'gutierrez',
    'torres', 'ramirez', 'nunez', 'marin', 'castro', 'medina', 'vega',
    'blanco', 'delgado', 'ramos', 'vargas', 'serrano', 'alonso', 'navarro',
    'silva', 'costa', 'santos', 'sousa', 'ferreira', 'pinto', 'carvalho',
    'lopes', 'ribeiro', 'alves', 'gomes', 'pereira', 'nunes',
})
_SURNAME_PARTICLES = frozenset({'de', 'del', 'la', 'los', 'las', 'y', 'e', 'i'})


def _extract_name_parts(norm_name):
    """Return (given_tokens, surname_tokens) from a normalized name string."""
    parts = [p for p in norm_name.split() if p]
    non_particle = [p for p in parts if p not in _SURNAME_PARTICLES]
    if len(non_particle) <= 1:
        return non_particle, []
    return [non_particle[0]], [p for p in non_particle[1:] if p not in _SURNAME_PARTICLES]


def _surname_rarity(surname_tokens, context_names):
    """Estimate surname rarity in [0.15, 0.9]; 0.9 = very rare, 0.15 = hyperfrequent.

    Requires at least 10 distinct context names to estimate frequency; otherwise
    returns 0.7 (moderately rare) to avoid false positives from small pools.
    """
    if not surname_tokens:
        return 0.0
    for tok in surname_tokens:
        if tok in _HYPERFREQUENT_ES:
            return 0.15
    if not context_names or len(context_names) < 10:
        return 0.7
    all_surn = []
    for name in context_names:
        _, st = _extract_name_parts(_norm_name(name))
        all_surn.extend(st)
    total = len(all_surn) or 1
    freq = sum(all_surn.count(tok) for tok in surname_tokens) / total
    return max(0.15, min(0.9, 0.9 - freq * 7.5))


def _fuzzy_overlap(list_a, list_b, threshold=80):
    """Fuzzy witness overlap with full-name and surname-only matching.

    Returns (overlap_coefficient_or_None, [match_dict, ...]) where each
    match_dict has keys: a, b, score, type ('full'|'surname'), rarity.
    """
    if not list_a or not list_b:
        return None, []
    norm_a = [(_norm_name(n), n) for n in list_a if n.strip()]
    norm_b = [(_norm_name(n), n) for n in list_b if n.strip()]
    if not norm_a or not norm_b:
        return None, []

    # Phase 1: full-name fuzzy matching
    matches, used_b = [], set()
    for na_n, na_o in norm_a:
        best_s, best_i = 0, -1
        for ib, (nb_n, _) in enumerate(norm_b):
            if ib in used_b:
                continue
            s = _rfuzz.token_sort_ratio(na_n, nb_n) if _CAND_HAS_RF else (100 if na_n == nb_n else 0)
            if s > best_s:
                best_s, best_i = s, ib
        if best_i >= 0 and best_s >= threshold:
            matches.append({"a": na_o, "b": norm_b[best_i][1], "score": best_s,
                            "type": "full", "rarity": 1.0})
            used_b.add(best_i)

    # Phase 2: surname-only matching for unmatched pairs
    context_names = [na_o for _, na_o in norm_a] + [nb_o for _, nb_o in norm_b]
    matched_a_idx = {i for i, (na_n, _) in enumerate(norm_a)
                     if any(m["a"] == na_n or m["a"] == norm_a[i][1] for m in matches)}
    # Rebuild unmatched indices correctly
    matched_a_names = {m["a"] for m in matches}
    unmatched_a = [(i, na_n, na_o) for i, (na_n, na_o) in enumerate(norm_a)
                   if na_o not in matched_a_names]
    unmatched_b = [(ib, nb_n, nb_o) for ib, (nb_n, nb_o) in enumerate(norm_b)
                   if ib not in used_b]

    surn_used_b = set()
    for _, na_n, na_o in unmatched_a:
        _, na_surn = _extract_name_parts(na_n)
        if not na_surn:
            continue
        best_rarity, best_ib, best_nb_o = 0.0, -1, ""
        for ib, nb_n, nb_o in unmatched_b:
            if ib in surn_used_b:
                continue
            _, nb_surn = _extract_name_parts(nb_n)
            if not nb_surn:
                continue
            # Check if any surname token fuzzy-matches
            hit = False
            for sa in na_surn:
                for sb in nb_surn:
                    s = (_rfuzz.token_sort_ratio(sa, sb) if _CAND_HAS_RF
                         else (100 if sa == sb else 0))
                    if s >= max(threshold, 85):
                        hit = True
                        break
                if hit:
                    break
            if not hit:
                continue
            rarity = _surname_rarity(na_surn, context_names)
            if rarity > best_rarity:
                best_rarity, best_ib, best_nb_o = rarity, ib, nb_o
        if best_ib >= 0:
            matches.append({"a": na_o, "b": best_nb_o, "score": best_rarity * 100,
                            "type": "surname", "rarity": best_rarity})
            surn_used_b.add(best_ib)

    # Overlap coefficient: full match = 1.0, surname match = rarity * 0.45
    n_min = min(len(norm_a), len(norm_b))
    if n_min == 0:
        return 0.0, matches
    weighted = sum(1.0 if m["type"] == "full" else m["rarity"] * 0.45 for m in matches)
    return min(1.0, weighted / n_min), matches


def _lookup_coords(place_query, place_coords, threshold=75):
    """Fuzzy lookup of a manually entered place name against known GRAMPS places."""
    if not place_query or not place_coords:
        return None, None
    q = _norm_name(place_query)
    best_s, best_c = 0, (None, None)
    for name, coords in place_coords.items():
        s = _rfuzz.token_sort_ratio(q, _norm_name(name)) if _CAND_HAS_RF else (100 if q == _norm_name(name) else 0)
        if s > best_s:
            best_s, best_c = s, coords
    return best_c if best_s >= threshold else (None, None)


def _score_candidate(target_witnesses, cand, typical_age, target_year,
                     target_lat, target_lon, place_coords, config):
    """Score a candidate against target marriage witnesses. Returns a result dict."""
    fuzzy_thr = config.get("fuzzy_thr", 80)
    geo_scale = config.get("geo_scale", 30.0)
    use_sib_mar = config.get("use_sib_mar", True)
    use_surnames = config.get("use_surnames", False)
    weights = config.get("weights", {"f1": 35, "f2": 20, "f3": 15, "f4": 15, "f5": 10, "f6": 5})

    res = {
        "name": cand.get("name", "?"),
        "f1_score": None, "f1_matches": [], "f1_nonmatches": [],
        "f2_score": None, "f2_matches": [],
        "f3_score": None, "f3_matches": [],
        "f4_score": None,
        "f5_score": None,
        "f6_score": None,
        "prob": 0.5,
        "main_factor": None,
        "_cand": cand,
    }

    # F1: own baptism witnesses
    f1, f1m = _fuzzy_overlap(target_witnesses, cand.get("bap_witnesses", []), fuzzy_thr)
    res["f1_score"], res["f1_matches"] = f1, f1m
    if f1 is not None:
        matched_tw = {m["a"] for m in f1m}
        res["f1_nonmatches"] = [w for w in target_witnesses if w not in matched_tw]

    # F2: siblings' baptism witnesses (union of all siblings)
    sib_bap_w = []
    for sib in cand.get("siblings", []):
        sib_bap_w.extend(sib.get("bap_witnesses", []))
    f2, f2m = _fuzzy_overlap(target_witnesses, sib_bap_w, fuzzy_thr)
    res["f2_score"], res["f2_matches"] = f2, f2m

    # F3: siblings' marriage witnesses
    if use_sib_mar:
        sib_mar_w = []
        for sib in cand.get("siblings", []):
            sib_mar_w.extend(sib.get("mar_witnesses", []))
        f3, f3m = _fuzzy_overlap(target_witnesses, sib_mar_w, fuzzy_thr)
        res["f3_score"], res["f3_matches"] = f3, f3m

    # F4: temporal coherence (Gaussian score centred on expected birth year)
    bap_yr = cand.get("bap_year")
    if bap_yr and target_year:
        sex = cand.get("sex", "M")
        mean_a, std_a, _, _ = typical_age.get(sex, (26.0, 6.0, 0, None))
        z = (bap_yr - (target_year - mean_a)) / max(std_a, 1.0)
        res["f4_score"] = math.exp(-0.5 * z * z)

    # F5: geographic coherence (exponential distance decay)
    clat, clon = _lookup_coords(cand.get("bap_place", ""), place_coords)
    if clat is not None and target_lat is not None:
        dist = _haversine_km(target_lat, target_lon, clat, clon)
        res["f5_score"] = math.exp(-dist / max(geo_scale, 1.0))

    # F6: candidate surname appears in target witnesses
    if use_surnames:
        name_parts = _norm_name(cand.get("name", "")).split()
        if len(name_parts) >= 2:
            cand_surnames = name_parts[1:]
            hits = 0
            for tw in target_witnesses:
                tw_n = _norm_name(tw)
                for s in cand_surnames:
                    hit = (_CAND_HAS_RF and _rfuzz.partial_ratio(s, tw_n) >= 85) or s in tw_n
                    if hit:
                        hits += 1
                        break
            if target_witnesses:
                res["f6_score"] = hits / len(target_witnesses)

    # Bayesian combination: product of likelihood ratios (prior applied by _apply_prior)
    factor_keys = ["f1", "f2", "f3", "f4", "f5", "f6"]
    scores_map = {k: res[f"{k}_score"] for k in factor_keys}
    active = [(k, weights.get(k, 0)) for k in factor_keys if scores_map[k] is not None]
    if not active:
        return res

    total_w = sum(w for _, w in active) or 1
    sensitivity = 4.0
    posterior_odds, best_dev, best_factor = 1.0, 0.0, None
    for fname, w in active:
        eff_w = w / total_w
        lr = math.exp(sensitivity * eff_w * (scores_map[fname] - 0.5))
        posterior_odds *= lr
        if abs(lr - 1.0) > best_dev:
            best_dev, best_factor = abs(lr - 1.0), fname

    res["prob"] = posterior_odds / (1.0 + posterior_odds)
    res["main_factor"] = best_factor
    return res


def _apply_prior(results):
    """Adjust raw Bayes scores with a uniform prior over n candidates."""
    n = len(results)
    if n <= 1:
        return results
    prior_odds = (1.0 / n) / (1.0 - 1.0 / n)
    for res in results:
        raw_odds = max(1e-9, res["prob"]) / max(1e-9, 1.0 - res["prob"])
        adj_odds = raw_odds * prior_odds
        res["prob"] = min(0.999, max(0.001, adj_odds / (1.0 + adj_odds)))
    return results


def _generate_narrative(all_results, target_info, typical_age_info, n_cands):
    """Generate a natural language summary of the identification results."""
    lines = []
    tw = target_info.get("witnesses", [])
    witnesses_str = ", ".join(f"*{w}*" for w in tw) if tw else "—"
    lines.append(t("gen_cand_narr_intro",
                   place=target_info.get("place") or "—",
                   year=target_info.get("year") or "—",
                   witnesses=witnesses_str,
                   n=n_cands))
    lines.append("")

    age_m = typical_age_info.get("M", (26.0, 6.0, 0, None))
    age_f = typical_age_info.get("F", (22.0, 5.0, 0, None))
    target_year = target_info.get("year")
    if age_m[2] >= 5 and age_f[2] >= 5 and target_year:
        y_min = int(target_year - age_m[0] - age_m[1])
        y_max = int(target_year - age_f[0] + age_f[1])
        lines.append(t("gen_cand_narr_age",
                       mean_m=age_m[0], mean_f=age_f[0],
                       n_m=age_m[2], n_f=age_f[2],
                       y_min=y_min, y_max=y_max))
    else:
        lines.append(t("gen_cand_narr_age_default"))
    lines.append("")

    for res in all_results:
        cand = res.get("_cand", {})
        cand_name = res.get("name", "?")
        bap_yr = cand.get("bap_year")
        bap_pl = cand.get("bap_place", "")
        bap_yr_str = str(bap_yr) if bap_yr else t("gen_cand_bap_year_unknown")
        bap_pl_str = bap_pl if bap_pl else t("gen_cand_bap_place_unknown")

        intro = t("gen_cand_narr_candidate_intro",
                  name=cand_name, bap_year_str=bap_yr_str, bap_place_str=bap_pl_str)

        f1m = res.get("f1_matches", [])
        if res.get("f1_score") is None:
            witness_part = t("gen_cand_narr_witnesses_no_data")
        elif f1m:
            mn = ", ".join(f"*{m['b']}*" for m in f1m[:3])
            if len(f1m) > 3:
                mn += f" (+{len(f1m) - 3})"
            witness_part = t("gen_cand_narr_witnesses_found", n=len(f1m), witness_list=mn)
        else:
            witness_part = t("gen_cand_narr_witnesses_none")

        f4 = res.get("f4_score")
        if f4 is None or not target_year:
            temporal_part = t("gen_cand_narr_temporal_nodata")
        else:
            sex = cand.get("sex", "M")
            ai = typical_age_info.get(sex, (26.0, 6.0, 0, None))
            exp_yr = target_year - ai[0]
            y_lo, y_hi = int(exp_yr - ai[1] * 1.5), int(exp_yr + ai[1] * 1.5)
            if bap_yr and y_lo <= bap_yr <= y_hi:
                temporal_part = t("gen_cand_narr_temporal_ok", year=bap_yr)
            elif bap_yr:
                temporal_part = t("gen_cand_narr_temporal_out",
                                  year=bap_yr, y_min=y_lo, y_max=y_hi)
            else:
                temporal_part = t("gen_cand_narr_temporal_nodata")

        para = f"{intro}{witness_part}; {temporal_part}."

        sibs = cand.get("siblings", [])
        sib_parts = []
        for sib in sibs:
            sib_n = sib.get("name", "?")
            for sib_w_list, match_key, no_match_key in [
                (sib.get("bap_witnesses", []), "gen_cand_narr_sib_bap_match", "gen_cand_narr_sib_bap_no_match"),
                (sib.get("mar_witnesses", []), "gen_cand_narr_sib_mar_match", "gen_cand_narr_sib_mar_no_match"),
            ]:
                if sib_w_list:
                    _, ms = _fuzzy_overlap(tw, sib_w_list, 80)
                    if ms:
                        sib_parts.append(t(match_key, name=sib_n, n_match=len(ms)))
                    else:
                        sib_parts.append(t(no_match_key, name=sib_n))
        if sib_parts:
            para += " " + t("gen_cand_narr_siblings", sibling_list="; ".join(sib_parts))

        prob = res.get("prob", 0.5)
        conf = (t("gen_cand_conf_high") if prob >= 0.70
                else t("gen_cand_conf_medium") if prob >= 0.40
                else t("gen_cand_conf_low"))
        para += " " + t("gen_cand_narr_prob", prob=prob, conf=conf)
        lines.append(para)
        lines.append("")

    sorted_r = sorted(all_results, key=lambda r: r.get("prob", 0), reverse=True)
    if not sorted_r:
        pass
    elif len(sorted_r) == 1:
        r = sorted_r[0]
        lines.append(t("gen_cand_narr_conclusion_one", name=r["name"], prob=r.get("prob", 0.5)))
    else:
        top, second = sorted_r[0], sorted_r[1]
        p_diff = top.get("prob", 0) - second.get("prob", 0)
        mf = top.get("main_factor")
        factor_label = t(f"gen_cand_narr_factor_{mf}") if mf else "—"
        if p_diff < 0.10:
            lines.append(t("gen_cand_narr_conclusion_tie",
                           c1=top["name"], c2=second["name"],
                           p1=top.get("prob", 0), p2=second.get("prob", 0)))
        else:
            lines.append(t("gen_cand_narr_conclusion_single",
                           winner=top["name"], prob=top.get("prob", 0),
                           main_factor=factor_label))

    return "\n".join(lines)


# ── Candidate state callbacks ────────────────────────────────────────────────

def _cand_add_candidate():
    new_id = str(_uuid_lib.uuid4())[:8]
    st.session_state.setdefault("cand_ids", []).append(new_id)
    st.session_state[f"cand_{new_id}_sib_ids"] = []


def _cand_remove_candidate(cid):
    ids = st.session_state.get("cand_ids", [])
    if cid in ids:
        ids.remove(cid)


def _cand_add_sibling(cid):
    sid = str(_uuid_lib.uuid4())[:8]
    st.session_state.setdefault(f"cand_{cid}_sib_ids", []).append(sid)


def _cand_remove_sibling(cid, sid):
    sibs = st.session_state.get(f"cand_{cid}_sib_ids", [])
    if sid in sibs:
        sibs.remove(sid)


def _read_candidate_data(cid):
    """Read all form widget values for a candidate from session_state."""
    name = st.session_state.get(f"cand_{cid}_name", "")
    bap_year = None
    try:
        s = str(st.session_state.get(f"cand_{cid}_bap_year", "") or "").strip()
        if s:
            bap_year = int(s)
    except ValueError:
        pass
    bap_place = st.session_state.get(f"cand_{cid}_bap_place", "")
    bap_witnesses = [w.strip() for w in
                     (st.session_state.get(f"cand_{cid}_bap_wit", "") or "").splitlines()
                     if w.strip()]
    siblings = []
    for sid in st.session_state.get(f"cand_{cid}_sib_ids", []):
        sb_yr = None
        try:
            s = str(st.session_state.get(f"cand_{cid}_{sid}_bap_yr", "") or "").strip()
            if s:
                sb_yr = int(s)
        except ValueError:
            pass
        sm_yr = None
        try:
            s = str(st.session_state.get(f"cand_{cid}_{sid}_mar_yr", "") or "").strip()
            if s:
                sm_yr = int(s)
        except ValueError:
            pass
        siblings.append({
            "name": st.session_state.get(f"cand_{cid}_{sid}_name", ""),
            "bap_year": sb_yr,
            "bap_place": st.session_state.get(f"cand_{cid}_{sid}_bap_pl", ""),
            "bap_witnesses": [w.strip() for w in
                              (st.session_state.get(f"cand_{cid}_{sid}_bap_wit", "") or "").splitlines()
                              if w.strip()],
            "mar_year": sm_yr,
            "mar_place": st.session_state.get(f"cand_{cid}_{sid}_mar_pl", ""),
            "mar_witnesses": [w.strip() for w in
                              (st.session_state.get(f"cand_{cid}_{sid}_mar_wit", "") or "").splitlines()
                              if w.strip()],
        })
    return {
        "id": cid,
        "name": name,
        "bap_year": bap_year,
        "bap_place": bap_place,
        "bap_witnesses": bap_witnesses,
        "siblings": siblings,
        "sex": "M",
    }


_CAND_AI_SYSTEM_PROMPT = (
    "Eres un genealogista experto en España pre-industrial. "
    "Se te proporciona un análisis probabilístico de candidatos a padre/madre de un individuo. "
    "Explica cuál es el más probable, qué evidencias son más sólidas, qué significan los "
    "patrones de apellidos y testigos, y qué registros adicionales (bautismales, matrimoniales, "
    "testamentarios) podrían confirmar la identidad. Sé concreto y cita los datos aportados. "
    "No inventes información que no aparezca en el contexto."
)


def _build_cand_ai_question(target_info: dict, results: list, narrative: str) -> str:
    parts = []
    year = target_info.get("year") or "?"
    place = target_info.get("place") or "?"
    witnesses = target_info.get("witnesses") or []
    parts.append(f"Matrimonio objetivo: año {year}, lugar {place}.")
    if witnesses:
        parts.append(f"Testigos: {', '.join(witnesses[:8])}.")
    parts.append("Candidatos ordenados por probabilidad:")
    for i, res in enumerate(results[:3], 1):
        prob = res.get("prob", 0)
        f1 = res.get("f1_score")
        f4 = res.get("f4_score")
        f5 = res.get("f5_score")
        detail = []
        if f1 is not None:
            detail.append(f"testigos={f1:.0%}")
        if f4 is not None:
            detail.append(f"temporal={f4:.0%}")
        if f5 is not None:
            detail.append(f"geog={f5:.0%}")
        n_matches = len(res.get("f1_matches") or [])
        if n_matches:
            detail.append(f"coincidencias={n_matches}")
        parts.append(f"{i}. {res['name']} ({prob:.0%}): {', '.join(detail) or 'sin detalles'}")
    if narrative:
        parts.append(f"Narrativa del sistema: {narrative[:400]}")
    parts.append(
        "Analiza los candidatos: ¿cuál es el más probable? Explica qué evidencias "
        "son más sólidas, qué significan los patrones de apellidos y testigos, y qué "
        "registros adicionales podrían confirmar la identidad."
    )
    return "\n".join(parts)


def _render_ai_candidatos(
    target_info: dict,
    results: list,
    narrative: str,
    content_bytes: bytes,
) -> None:
    with st.expander(t("ai_cand_expander_label"), expanded=False):
        st.caption(t("ai_cand_expander_caption"))
        results_hash = hash(str([(r.get("name"), r.get("prob")) for r in results]))
        if st.button(t("ai_cand_generate_btn"), key="cand_ai_generate_btn"):
            st.session_state["cand_ai_pending"] = True
            st.session_state["cand_ai_pending_hash"] = results_hash
        if st.session_state.get("cand_ai_pending") and st.session_state.get("cand_ai_pending_hash") == results_hash:
            question = _build_cand_ai_question(target_info, results, narrative)
            with st.spinner(t("ai_cand_thinking")):
                from modules.rag_assistant.app import answer_oneshot
                answer, error = answer_oneshot(question, content_bytes, None, _CAND_AI_SYSTEM_PROMPT)
            if answer:
                st.session_state["cand_ai_answer"] = answer
                st.session_state["cand_ai_answer_hash"] = results_hash
            else:
                st.warning(error or t("ai_cand_no_index"))
            st.session_state["cand_ai_pending"] = False
        cached = st.session_state.get("cand_ai_answer")
        cached_hash = st.session_state.get("cand_ai_answer_hash")
        if cached:
            if cached_hash == results_hash:
                st.markdown(cached)
            else:
                st.info(t("ai_cand_stale_hint"))


# ============================================================
# Sub-página: Identificación de candidatos
# ============================================================

def page_identificacion_candidatos(content_bytes):
    section_header(t("gen_cand_title"), t("gen_cand_caption"), icon=":material/person_search:", level=0)

    # ── Cache parse (re-runs are fast; full parse only on file change) ────────
    if content_bytes is None:
        # Fuente: Gramps Web API — usar projecciones pre-cargadas en render_page
        people_ext   = st.session_state.get("_gen_api_people_ext", {})
        families_ext = st.session_state.get("_gen_api_families_ext", {})
        place_coords = {}
        witness_per_ev = {}
        fam_mar_ev = {}
        override_db = st.session_state.get("_gramps_web_db_override")
        if override_db:
            place_coords = {pl.name: (pl.lat, pl.lon) for pl in override_db.places.values() if pl.lat is not None}
            # witness_per_ev y fam_mar_ev desde override_db
            for ev_h, ev in override_db.events.items():
                if ev.witnesses:
                    witness_per_ev[ev_h] = [w.name for w in ev.witnesses]
            for fam in override_db.families.values():
                for ref in ([] if not hasattr(fam, '_event_refs') else fam._event_refs):
                    pass
        st.session_state.update({
            "_cand_phash": "api_override",
            "_cand_people": people_ext,
            "_cand_families": families_ext,
            "_cand_place_coords": place_coords,
            "_cand_wit_ev": witness_per_ev,
            "_cand_fam_mar": fam_mar_ev,
        })
    else:
        content_hash = hash(content_bytes if isinstance(content_bytes, bytes) else bytes(content_bytes))
        if st.session_state.get("_cand_phash") != content_hash:
            people_ext, families_ext = _cached_parse_extended(content_bytes)
            _, place_coords, witness_per_ev, fam_mar_ev = _parse_cand_extra(content_bytes)
            st.session_state.update({
                "_cand_phash": content_hash,
                "_cand_people": people_ext,
                "_cand_families": families_ext,
                "_cand_place_coords": place_coords,
                "_cand_wit_ev": witness_per_ev,
                "_cand_fam_mar": fam_mar_ev,
            })

    people_ext = st.session_state["_cand_people"]
    families_ext = st.session_state["_cand_families"]
    place_coords = st.session_state["_cand_place_coords"]
    witness_per_ev = st.session_state["_cand_wit_ev"]
    fam_mar_ev = st.session_state["_cand_fam_mar"]

    # ── Section 1: Target marriage ───────────────────────────────────────────
    st.markdown(t("gen_cand_target_header"))
    st.caption(t("gen_cand_target_help"))

    fam_options = {}
    for fid, fam in families_ext.items():
        my = fam.get("marriage_year") or "?"
        mp = fam.get("marriage_place") or "—"
        hn = people_ext.get(fam.get("husband") or "", {}).get("name", "—")
        wn = people_ext.get(fam.get("wife") or "", {}).get("name", "—")
        fam_options[fid] = f"{hn} & {wn} ({my}, {mp})"

    if not fam_options:
        st.warning(t("gen_cand_no_marriages"))
        return

    sorted_fids = sorted(fam_options.keys(),
                         key=lambda f: families_ext[f].get("marriage_year") or 9999)

    selected_fid = st.selectbox(
        t("gen_cand_select_marriage"),
        options=sorted_fids,
        format_func=lambda f: fam_options[f],
        key="cand_target_fid",
    )

    target_witnesses, target_year, target_place = [], None, None
    target_lat = target_lon = None

    if selected_fid:
        fam = families_ext[selected_fid]
        target_year = fam.get("marriage_year")
        target_place = fam.get("marriage_place", "")
        mar_ev_h = fam_mar_ev.get(selected_fid)
        if mar_ev_h:
            target_witnesses = witness_per_ev.get(mar_ev_h, [])
        if target_place:
            if target_place in place_coords:
                target_lat, target_lon = place_coords[target_place]
            else:
                target_lat, target_lon = _lookup_coords(target_place, place_coords)

        if target_witnesses:
            st.success(f"**{t('gen_cand_witnesses_label')}** {', '.join(target_witnesses)}")
        else:
            st.info(t("gen_cand_no_witnesses"))

    # Typical marriage age from tree
    typical_age = {"M": (26.0, 6.0, 0, None), "F": (22.0, 5.0, 0, None)}
    if target_year:
        typical_age = _compute_typical_marriage_age(
            people_ext, families_ext, target_year, target_lat, target_lon
        )

    with st.expander(t("gen_cand_typical_age_header"), expanded=False):
        for sex, fmt_key, def_key in [
            ("M", "gen_cand_typical_age_male_fmt", "gen_cand_typical_age_default_m"),
            ("F", "gen_cand_typical_age_female_fmt", "gen_cand_typical_age_default_f"),
        ]:
            mean_a, std_a, n_s, window = typical_age[sex]
            if n_s >= 5:
                st.write(t(fmt_key, mean=mean_a, std=std_a, n=n_s))
                if window and window > 30:
                    st.caption(t("gen_cand_typical_age_expanded_window", yrs=window))
            else:
                st.caption(t(def_key))

    st.markdown("---")

    # ── Section 2: Candidates ────────────────────────────────────────────────
    st.markdown(t("gen_cand_candidates_header"))
    st.caption(t("gen_cand_candidates_help"))

    st.session_state.setdefault("cand_ids", [])
    cand_ids = st.session_state["cand_ids"]

    col_add, _ = st.columns([1, 5])
    with col_add:
        if len(cand_ids) < 6:
            st.button(t("gen_cand_add_btn"), key="cand_add_btn",
                      on_click=_cand_add_candidate)
        else:
            st.warning(t("gen_cand_max_reached"))

    for idx, cid in enumerate(list(cand_ids)):
        name_preview = st.session_state.get(f"cand_{cid}_name", "")
        exp_label = (t("gen_cand_candidate_label", n=idx + 1, name=name_preview)
                     if name_preview
                     else t("gen_cand_candidate_label_empty", n=idx + 1))

        with st.expander(exp_label, expanded=True):
            c_name_col, c_rm_col = st.columns([5, 1])
            with c_name_col:
                st.text_input(t("gen_cand_name"), key=f"cand_{cid}_name")
            with c_rm_col:
                st.write("")
                st.button(t("gen_cand_remove_btn"), key=f"rm_{cid}",
                          on_click=_cand_remove_candidate, args=(cid,))

            yr_col, pl_col = st.columns(2)
            with yr_col:
                st.text_input(t("gen_cand_baptism_year"), key=f"cand_{cid}_bap_year",
                              placeholder="ej. 1543")
            with pl_col:
                st.text_input(t("gen_cand_baptism_place"), key=f"cand_{cid}_bap_place")

            st.text_area(t("gen_cand_baptism_witnesses"), key=f"cand_{cid}_bap_wit",
                         height=100, help=t("gen_cand_baptism_witnesses_help"))

            # Siblings section
            st.markdown(t("gen_cand_siblings_header"))
            sib_ids = st.session_state.get(f"cand_{cid}_sib_ids", [])

            for sidx, sid in enumerate(list(sib_ids)):
                sib_name_prev = st.session_state.get(f"cand_{cid}_{sid}_name", "")
                sib_label = (t("gen_cand_sibling_label", n=sidx + 1, name=sib_name_prev)
                             if sib_name_prev
                             else t("gen_cand_sibling_label_empty", n=sidx + 1))
                st.markdown(f"**{sib_label}**")
                s1, s2, s3, s4 = st.columns([3, 1, 1, 1])
                with s1:
                    st.text_input(t("gen_cand_sib_name"), key=f"cand_{cid}_{sid}_name")
                with s2:
                    st.text_input(t("gen_cand_sib_bap_year"),
                                  key=f"cand_{cid}_{sid}_bap_yr", placeholder="ej. 1545")
                with s3:
                    st.text_input(t("gen_cand_sib_bap_place"),
                                  key=f"cand_{cid}_{sid}_bap_pl")
                with s4:
                    st.write("")
                    st.button(t("gen_cand_remove_sibling_btn"),
                              key=f"rm_sib_{cid}_{sid}",
                              on_click=_cand_remove_sibling, args=(cid, sid))
                st.text_area(t("gen_cand_sib_bap_witnesses"),
                             key=f"cand_{cid}_{sid}_bap_wit", height=75)
                m1, m2 = st.columns(2)
                with m1:
                    st.text_input(t("gen_cand_sib_mar_year"),
                                  key=f"cand_{cid}_{sid}_mar_yr", placeholder="ej. 1569")
                with m2:
                    st.text_input(t("gen_cand_sib_mar_place"),
                                  key=f"cand_{cid}_{sid}_mar_pl")
                st.text_area(t("gen_cand_sib_mar_witnesses"),
                             key=f"cand_{cid}_{sid}_mar_wit", height=75)
                st.markdown("---")

            st.button(t("gen_cand_add_sibling_btn"), key=f"add_sib_{cid}",
                      on_click=_cand_add_sibling, args=(cid,))

    st.markdown("---")

    # ── Config (collapsed by default) ────────────────────────────────────────
    with st.expander(t("gen_cand_config_header"), expanded=False):
        st.caption(t("gen_cand_weights_note"))
        fuzzy_thr = st.slider(t("gen_cand_fuzzy_label"), 60, 100, 80, key="cand_fuzzy_thr")
        geo_scale = st.slider(t("gen_cand_geo_scale_label"), 5, 200, 30, key="cand_geo_scale")
        use_sib_mar = st.checkbox(t("gen_cand_use_sib_mar"), value=True, key="cand_use_sib_mar")
        use_surnames = st.checkbox(t("gen_cand_use_surnames"), value=False, key="cand_use_surnames")
        wc1, wc2, wc3 = st.columns(3)
        with wc1:
            w_f1 = st.slider(t("gen_cand_weight_f1"), 0, 100, 35, key="cand_w_f1")
            w_f2 = st.slider(t("gen_cand_weight_f2"), 0, 100, 20, key="cand_w_f2")
        with wc2:
            w_f3 = st.slider(t("gen_cand_weight_f3"), 0, 100, 15, key="cand_w_f3")
            w_f4 = st.slider(t("gen_cand_weight_f4"), 0, 100, 15, key="cand_w_f4")
        with wc3:
            w_f5 = st.slider(t("gen_cand_weight_f5"), 0, 100, 10, key="cand_w_f5")
            w_f6 = st.slider(t("gen_cand_weight_f6"), 0, 100, 5, key="cand_w_f6")

    config = {
        "fuzzy_thr": st.session_state.get("cand_fuzzy_thr", 80),
        "geo_scale": float(st.session_state.get("cand_geo_scale", 30)),
        "use_sib_mar": st.session_state.get("cand_use_sib_mar", True),
        "use_surnames": st.session_state.get("cand_use_surnames", False),
        "weights": {
            "f1": st.session_state.get("cand_w_f1", 35),
            "f2": st.session_state.get("cand_w_f2", 20),
            "f3": st.session_state.get("cand_w_f3", 15),
            "f4": st.session_state.get("cand_w_f4", 15),
            "f5": st.session_state.get("cand_w_f5", 10),
            "f6": st.session_state.get("cand_w_f6", 5),
        },
    }

    # ── Calculate ────────────────────────────────────────────────────────────
    if st.button(t("gen_cand_calculate_btn"), type="primary", key="cand_calc_btn"):
        if not cand_ids:
            st.warning(t("gen_cand_no_candidates"))
        else:
            candidates = [_read_candidate_data(cid) for cid in cand_ids]
            results = [
                _score_candidate(target_witnesses, cand, typical_age, target_year,
                                 target_lat, target_lon, place_coords, config)
                for cand in candidates
            ]
            results = _apply_prior(results)
            results.sort(key=lambda r: r.get("prob", 0), reverse=True)
            st.session_state["cand_results"] = results
            st.session_state["cand_target_info"] = {
                "witnesses": target_witnesses,
                "year": target_year,
                "place": target_place,
            }
            st.session_state["cand_typical_age"] = typical_age

    # ── Results ──────────────────────────────────────────────────────────────
    results = st.session_state.get("cand_results")
    if not results:
        return

    st.markdown(t("gen_cand_results_header"))

    nd = t("gen_cand_no_data_cell")

    def _fmt(s):
        return nd if s is None else f"{s:.0%}"

    def _conf(p):
        return (t("gen_cand_conf_high") if p >= 0.70
                else t("gen_cand_conf_medium") if p >= 0.40
                else t("gen_cand_conf_low"))

    rows = []
    for res in results:
        p = res.get("prob", 0)
        rows.append({
            t("gen_cand_col_candidate"): res["name"],
            t("gen_cand_col_prob"): f"{p:.0%}  {_conf(p)}",
            t("gen_cand_col_f1"): _fmt(res.get("f1_score")),
            t("gen_cand_col_f2"): _fmt(res.get("f2_score")),
            t("gen_cand_col_f3"): _fmt(res.get("f3_score")),
            t("gen_cand_col_f4"): _fmt(res.get("f4_score")),
            t("gen_cand_col_f5"): _fmt(res.get("f5_score")),
            t("gen_cand_col_f6"): _fmt(res.get("f6_score")),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    for res in results:
        p = res.get("prob", 0)
        st.progress(p, text=f"{res['name']}: {p:.0%}  {_conf(p)}")

    for res in results:
        with st.expander(f"🔍 {res['name']}", expanded=False):
            for matches, label_suffix in [
                (res.get("f1_matches", []), "bautismo"),
                (res.get("f2_matches", []), "bautismos hermanos"),
                (res.get("f3_matches", []), "matrimonios hermanos"),
            ]:
                if matches:
                    st.markdown(f"**{t('gen_cand_detail_matches')}** ({label_suffix})")
                    for m in matches:
                        if m["type"] == "full":
                            st.write(f"  • {m['a']} ↔ {m['b']} ({m['score']:.0f}%)")
                        else:
                            st.write(f"  • {m['a']} ≈ {m['b']} (apellido, rareza {m['rarity']:.0%})")

            no_m = res.get("f1_nonmatches", [])
            if no_m:
                st.markdown(f"**{t('gen_cand_detail_nonmatches')}** (bautismo)")
                st.write("  • " + ", ".join(no_m))

            if not res.get("f1_matches") and res.get("f1_score") is not None:
                st.info(t("gen_cand_detail_no_matches"))

    st.markdown("---")

    # ── Narrative summary ─────────────────────────────────────────────────────
    st.markdown(t("gen_cand_narrative_header"))
    target_info = st.session_state.get("cand_target_info", {})
    typ_age = st.session_state.get("cand_typical_age", typical_age)
    narrative = _generate_narrative(results, target_info, typ_age, len(results))
    st.markdown(narrative)

    _render_ai_candidatos(target_info, results, narrative, content_bytes)


def page_onomastics(content_bytes):
    """
    Mide, dentro del propio árbol cargado, la tasa de cumplimiento del
    patrón clásico de nombres de abuelos, agrupada por región (lugar de
    nacimiento/bautismo del nieto). No asume que el patrón se cumpla en
    ninguna proporción concreta — solo reporta una tasa cuando hay
    suficientes casos evaluables, controlado por gen_ono_min_cases.
    """
    from modules.shared.onomastics import (
        compute_regional_naming_stats,
        find_grandparent_naming_matches,
    )

    section_header(t("gen_ono_title"), t("gen_ono_caption"), icon=":material/sort_by_alpha:", level=0)
    st.info(t("gen_ono_disclaimer"))

    min_cases = st.session_state.get("gen_ono_min_cases", 8)

    if content_bytes is None:
        people_ext   = st.session_state.get("_gen_api_people_ext", {})
        families_ext = st.session_state.get("_gen_api_families_ext", {})
    else:
        people_ext, families_ext = _cached_parse_extended(content_bytes)

    with st.spinner(t("gen_inc_computing")):
        checks = find_grandparent_naming_matches(people_ext, families_ext)
        regional_stats = compute_regional_naming_stats(checks, min_cases=min_cases)

    evaluable = [c for c in checks if c.matched is not None]
    if not evaluable:
        st.warning(t("gen_ono_no_data"))
        return

    n_matched_total = sum(1 for c in evaluable if c.matched)
    st.markdown(t("gen_ono_global_summary", n_evaluable=len(evaluable), rate=n_matched_total / len(evaluable)))

    rows = []
    n_insufficient = 0
    for region, by_rule in regional_stats.items():
        for rule, stat in by_rule.items():
            if stat.rate is None:
                n_insufficient += 1
                continue
            rows.append({
                t("gen_ono_col_region"): region,
                t("gen_ono_col_rule"):   t(f"gen_ono_rule_{rule}"),
                t("gen_ono_col_n"):      stat.n_evaluable,
                t("gen_ono_col_rate"):   f"{stat.rate:.0%}",
            })

    if rows:
        rows.sort(key=lambda r: (-r[t("gen_ono_col_n")]))
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)
    else:
        st.warning(t("gen_ono_no_data"))

    if n_insufficient:
        st.caption(t("gen_ono_insufficient_note", n=n_insufficient))


# ============================================================
# Interfaz pública
# ============================================================

def render_sidebar_upload():
    st.sidebar.markdown(t("gen_sidebar_header"))

    if st.session_state.get("gramps_web_connected"):
        st.sidebar.info(t("gramps_web_source_active"))
    else:
        shared_bytes = st.session_state.get('shared_gramps_bytes')
        shared_name = st.session_state.get('shared_gramps_name', '')

        if shared_bytes:
            st.sidebar.success(f"📂 {shared_name}")
        else:
            uploaded = st.sidebar.file_uploader(
                t("upload_file"),
                type=['gramps'],
                key='gen_uploader',
            )
            if uploaded:
                content = uploaded.read()
                st.session_state['shared_gramps_bytes'] = content
                st.session_state['shared_gramps_name'] = uploaded.name
                st.session_state['gen_uploaded_bytes'] = content


def render_sidebar():
    st.sidebar.markdown("---")
    st.sidebar.radio(
        t("gen_subpage_selector"),
        [t("gen_subpage_extremos"), t("gen_subpage_inconsistencias"),
         t("gen_subpage_contexto"), t("gen_subpage_onomastics")],
        key='gen_active_subpage_label',
    )

    active = st.session_state.get('gen_active_subpage_label', '')
    if active == t("gen_subpage_onomastics"):
        st.sidebar.markdown("---")
        st.sidebar.number_input(
            t("gen_ono_min_cases_label"), min_value=3, max_value=50, value=8, step=1,
            key="gen_ono_min_cases",
        )


def render_page(ctx=None):
    _db = (ctx.gramps.db if ctx is not None else None) \
          or st.session_state.get("_gramps_web_db_override")
    if _db is not None:
        # Precomputar proyecciones del DB para que subfunciones las encuentren
        st.session_state["_gen_api_people_ext"]   = _db.to_persons_ext()
        st.session_state["_gen_api_families_ext"] = _db.to_families_ext()
        content_bytes = None
    else:
        content_bytes = (ctx.gramps.bytes_ if ctx is not None else None) \
                        or st.session_state.get('gen_uploaded_bytes') \
                        or st.session_state.get('shared_gramps_bytes')
        st.session_state.pop("_gen_api_people_ext", None)
        st.session_state.pop("_gen_api_families_ext", None)
        if not content_bytes:
            st.info(t("gen_ext_no_file"))
            return

    active = st.session_state.get('gen_active_subpage_label', '')
    if active == t("gen_subpage_inconsistencias"):
        page_inconsistencias(content_bytes)
    elif active == t("gen_subpage_contexto"):
        page_contexto_historico(content_bytes)
    elif active == t("gen_subpage_onomastics"):
        page_onomastics(content_bytes)
    else:
        page_extremos(content_bytes)


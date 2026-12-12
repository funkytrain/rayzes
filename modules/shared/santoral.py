"""
Calendario litúrgico (santoral) para cotejar nombres de pila contra la fecha
de bautismo — idea 4 del brainstorming de nuevas funcionalidades.

Objetivo: detectar cuándo un nombre de pila probablemente se debe a la
práctica histórica española de "poner el nombre del santo del día", y usar
esa coincidencia (o su ausencia) como señal orientativa, nunca concluyente.

Limitaciones deliberadas, comunicadas también en la UI:
  - El santoral varía por diócesis y época; esta tabla usa el santoral
    romano general, no advocaciones locales (ermitas, patronazgos
    particulares de cada parroquia).
  - Cubre los nombres de pila más frecuentes en registros parroquiales
    españoles de los siglos XVI-XIX (ver tests/test_santoral.py para la
    lista de referencia extraída de un árbol real), no las 365+ advocaciones
    completas del santoral romano.
  - Muchas partidas históricas solo registran año, o año y mes, sin día
    (dateval incompleto de GRAMPS) — en esos casos la comparación no es
    posible y se devuelve explícitamente 'sin fecha completa', nunca una
    suposición.

Funciones puras — sin imports de Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from modules.shared.utils import strip_accents


# ─────────────────────────────────────────────────────────────────────────────
# Tabla de santoral — clave 'MM-DD' → lista de advocaciones principales
# ─────────────────────────────────────────────────────────────────────────────
# Fuente: santoral romano general (estable desde la reforma tridentina),
# restringido a las advocaciones más comunes como nombre de pila en España.
# No pretende ser exhaustivo; ver el docstring del módulo.

SANTORAL: dict[str, list[str]] = {
    "01-01": ["María", "Fulgencio"],
    "01-05": ["Amelia"],
    "01-06": ["Melchor", "Gaspar", "Baltasar"],
    "01-07": ["Raimundo"],
    "01-13": ["Gumersindo"],
    "01-14": ["Hilario"],
    "01-17": ["Antonio"],
    "01-18": ["Prisca"],
    "01-20": ["Sebastián", "Fabián"],
    "01-21": ["Inés"],
    "01-22": ["Vicente"],
    "01-24": ["Francisco de Sales"],
    "01-25": ["Pablo"],
    "01-28": ["Tomás de Aquino"],
    "01-31": ["Juan Bosco"],
    "02-01": ["Cecilio"],
    "02-02": ["María"],
    "02-03": ["Blas"],
    "02-05": ["Águeda", "Agueda"],
    "02-06": ["Dorotea"],
    "02-08": ["Jerónimo"],
    "02-09": ["Apolonia"],
    "02-10": ["Escolástica"],
    "02-11": ["María"],
    "02-14": ["Valentín"],
    "02-22": ["Pedro"],
    "02-23": ["Policarpo"],
    "02-27": ["Gabriel"],
    "03-01": ["Rosendo"],
    "03-07": ["Perpetua", "Felicidad"],
    "03-08": ["Juan de Dios"],
    "03-09": ["Francisca"],
    "03-17": ["Patricio"],
    "03-18": ["Cirilo"],
    "03-19": ["José", "Josefa", "Josefina"],
    "03-20": ["Martín"],
    "03-23": ["Toribio"],
    "03-25": ["María"],
    "03-27": ["Ruperto"],
    "04-02": ["Francisco de Paula"],
    "04-04": ["Isidoro"],
    "04-05": ["Vicente"],
    "04-07": ["Juan Bautista de la Salle"],
    "04-11": ["Estanislao"],
    "04-13": ["Martín"],
    "04-21": ["Anselmo"],
    "04-23": ["Jorge", "Adalberto"],
    "04-24": ["Fidel"],
    "04-25": ["Marcos"],
    "04-28": ["Luis"],
    "04-29": ["Catalina"],
    "04-30": ["Pío", "Catalina"],
    "05-01": ["José"],
    "05-02": ["Atanasio"],
    "05-03": ["Felipe", "Santiago"],
    "05-10": ["Antonino"],
    "05-12": ["Pancracio", "Domingo"],
    "05-13": ["María"],
    "05-14": ["Matías"],
    "05-15": ["Isidro", "Isidoro"],
    "05-16": ["Juan Nepomuceno"],
    "05-18": ["Erico"],
    "05-20": ["Bernardino"],
    "05-25": ["Gregorio", "Beda"],
    "05-26": ["Felipe Neri"],
    "05-27": ["Agustín"],
    "05-30": ["Fernando"],
    "05-31": ["María", "Petronila"],
    "06-01": ["Justino"],
    "06-02": ["Marcelino"],
    "06-05": ["Bonifacio"],
    "06-06": ["Norberto"],
    "06-09": ["Efrén", "Primo"],
    "06-11": ["Bernabé"],
    "06-13": ["Antonio"],
    "06-15": ["Vito"],
    "06-19": ["Gervasio", "Protasio"],
    "06-21": ["Luis Gonzaga"],
    "06-22": ["Paulino"],
    "06-24": ["Juan Bautista"],
    "06-26": ["Pelayo"],
    "06-27": ["Ladislao"],
    "06-28": ["Ireneo"],
    "06-29": ["Pedro", "Pablo"],
    "06-30": ["Marcial"],
    "07-01": ["Aarón"],
    "07-02": ["Visitación de María"],
    "07-03": ["Tomás"],
    "07-04": ["Isabel", "Ulrico"],
    "07-06": ["María Goretti"],
    "07-07": ["Fermín"],
    "07-08": ["Isaías"],
    "07-11": ["Benito"],
    "07-12": ["Juan Gualberto"],
    "07-15": ["Buenaventura"],
    "07-16": ["Carmen", "María del Carmen"],
    "07-17": ["Marcelina"],
    "07-18": ["Federico"],
    "07-20": ["Elías", "Margarita"],
    "07-21": ["Práxedes"],
    "07-22": ["María Magdalena"],
    "07-23": ["Apolinar"],
    "07-25": ["Santiago", "Cristóbal"],
    "07-26": ["Ana", "Joaquín"],
    "07-28": ["Nazario", "Víctor"],
    "07-29": ["Marta"],
    "07-30": ["Rufino"],
    "07-31": ["Ignacio"],
    "08-01": ["Félix"],
    "08-04": ["Domingo"],
    "08-05": ["María de las Nieves"],
    "08-06": ["Salvador"],
    "08-08": ["Domingo"],
    "08-10": ["Lorenzo"],
    "08-11": ["Clara"],
    "08-12": ["Eusebio"],
    "08-13": ["Hipólito"],
    "08-14": ["Maximiliano"],
    "08-15": ["María", "Asunción"],
    "08-16": ["Roque"],
    "08-18": ["Elena", "Elena de la Cruz"],
    "08-19": ["Mariano"],
    "08-20": ["Bernardo"],
    "08-21": ["Pío"],
    "08-22": ["María Reina"],
    "08-24": ["Bartolomé"],
    "08-25": ["Luis", "Luisa"],
    "08-27": ["Mónica"],
    "08-28": ["Agustín"],
    "08-29": ["Juan Bautista"],
    "08-30": ["Rosa"],
    "08-31": ["Ramón"],
    "09-01": ["Gil"],
    "09-03": ["Gregorio"],
    "09-06": ["Zacarías", "Petronila"],
    "09-08": ["María"],
    "09-09": ["Pedro Claver"],
    "09-11": ["Vicente"],
    "09-13": ["Juan Crisóstomo"],
    "09-14": ["Cruz", "Santa Cruz"],
    "09-15": ["María de los Dolores", "Dolores"],
    "09-16": ["Cornelio", "Cipriano", "Eufemia"],
    "09-17": ["Hildegarda"],
    "09-18": ["José de Cupertino"],
    "09-19": ["Jenaro"],
    "09-20": ["Eustaquio"],
    "09-21": ["Mateo"],
    "09-23": ["Lino"],
    "09-24": ["María de la Merced", "Mercedes"],
    "09-26": ["Cosme", "Damián"],
    "09-27": ["Vicente de Paúl"],
    "09-29": ["Miguel", "Gabriel", "Rafael"],
    "09-30": ["Jerónimo"],
    "10-01": ["Teresa del Niño Jesús"],
    "10-02": ["Ángeles Custodios"],
    "10-04": ["Francisco de Asís"],
    "10-06": ["Bruno"],
    "10-07": ["María del Rosario", "Rosario"],
    "10-09": ["Dionisio"],
    "10-12": ["María del Pilar", "Pilar"],
    "10-14": ["Calixto"],
    "10-15": ["Teresa"],
    "10-16": ["Margarita"],
    "10-17": ["Ignacio de Antioquía"],
    "10-18": ["Lucas"],
    "10-19": ["Pedro de Alcántara"],
    "10-20": ["Irene"],
    "10-22": ["María Salomé"],
    "10-23": ["Juan de Capistrano"],
    "10-24": ["Rafael"],
    "10-28": ["Simón", "Judas Tadeo"],
    "11-01": ["Todos los Santos"],
    "11-03": ["Martín de Porres"],
    "11-04": ["Carlos Borromeo"],
    "11-09": ["Ernesto"],
    "11-10": ["León"],
    "11-11": ["Martín"],
    "11-12": ["Josafat"],
    "11-13": ["Diego"],
    "11-15": ["Alberto Magno"],
    "11-16": ["Margarita", "Gertrudis"],
    "11-17": ["Isabel de Hungría"],
    "11-19": ["Isabel"],
    "11-21": ["María Presentación"],
    "11-22": ["Cecilia"],
    "11-23": ["Clemente"],
    "11-25": ["Catalina"],
    "11-26": ["Silvestre"],
    "11-29": ["Saturnino"],
    "11-30": ["Andrés"],
    "12-03": ["Francisco Javier"],
    "12-04": ["Bárbara"],
    "12-06": ["Nicolás"],
    "12-07": ["Ambrosio"],
    "12-08": ["María", "Inmaculada Concepción"],
    "12-09": ["Leocadia"],
    "12-10": ["Eulalia"],
    "12-11": ["Dámaso"],
    "12-12": ["María de Guadalupe", "Guadalupe"],
    "12-13": ["Lucía"],
    "12-16": ["Adelaida"],
    "12-21": ["Pedro Canisio", "Tomás"],
    "12-25": ["Jesús", "Emmanuel", "Manuel"],
    "12-26": ["Esteban"],
    "12-27": ["Juan"],
    "12-28": ["Santos Inocentes"],
    "12-29": ["Tomás Becket"],
    "12-31": ["Silvestre"],
}


# ─────────────────────────────────────────────────────────────────────────────
# Normalización de nombres (acentos + variantes ortográficas históricas)
# ─────────────────────────────────────────────────────────────────────────────
# Grafías históricas frecuentes en registros parroquiales españoles (ss. XVI-
# XIX), observadas en datos reales (ver tests/test_santoral.py), mapeadas a
# su forma moderna equivalente para poder cotejarlas contra SANTORAL.

_HISTORICAL_VARIANTS: dict[str, str] = {
    # José / Josefa — la variante más frecuente en los registros
    "joseph": "jose", "josepha": "josefa", "jusepa": "josefa", "jusep": "jose",
    "juseph": "jose", "jusepe": "jose", "josef": "jose", "josefina": "josefa",
    # Juan
    "joan": "juan",
    # Catalina
    "cathalina": "catalina",
    # Isabel
    "ysabel": "isabel",
    # María
    "maria": "maria",  # normalizado por strip_accents; se mantiene explícito por claridad
    # Vicente/a
    "vicenta": "vicente",
    # Teresa
    "theresa": "teresa",
    # Águeda
    "agueda": "agueda",
    # Magdalena
    "madalena": "magdalena",
    # Pedro (variante catalana/aragonesa antigua)
    "pere": "pedro",
    # Andrés (variante catalana antigua)
    "andreu": "andres",
}

# Partículas/preposiciones que nunca son nombre de pila — se excluyen al
# extraer los tokens de nombre de un GrampsPerson.name completo.
_NAME_PARTICLES = {"de", "del", "de la", "la", "las", "los", "y"}


def _normalize_given_name(token: str) -> str:
    """Normaliza un único token de nombre de pila para comparar contra el santoral."""
    base = strip_accents(token).lower().strip()
    return _HISTORICAL_VARIANTS.get(base, base)


def normalize_santoral_key(saint_name: str) -> str:
    """Normaliza una entrada de SANTORAL (puede llevar varias palabras, p.ej.
    'Francisco de Sales') a su forma comparable con un token de nombre de pila:
    se usa solo la primera palabra significativa (no partícula)."""
    words = [w for w in saint_name.split() if strip_accents(w).lower() not in _NAME_PARTICLES]
    if not words:
        return ""
    return _normalize_given_name(words[0])


def extract_given_name_tokens(full_name: str) -> list[str]:
    """
    Heurística de extracción de nombre(s) de pila a partir de un nombre
    GRAMPS completo sin separación given/surname (ver limitación documentada
    en gramps_parser.py: el parser no conserva esa separación).

    Asume el sistema de apellidos español (2 apellidos finales) y descarta
    partículas nobiliarias/preposiciones. Nombres compuestos como
    "María Petronila" o "Pedro Joseph" se devuelven completos (ambos tokens),
    porque el santo del día puede corresponder a cualquiera de ellos.
    """
    if not full_name:
        return []
    raw_tokens = full_name.split()
    tokens = [tok for tok in raw_tokens if strip_accents(tok).lower() not in _NAME_PARTICLES]
    if len(tokens) <= 1:
        return tokens
    if len(tokens) == 2:
        # Ambiguo con un solo apellido: se asume 1 nombre + 1 apellido.
        return tokens[:1]
    # 3+ tokens: se asumen los últimos 2 como apellidos (sistema español).
    return tokens[:-2] if len(tokens) > 2 else tokens[:1]


# ─────────────────────────────────────────────────────────────────────────────
# Comparación fecha ↔ nombre
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class SantoralMatch:
    has_full_date: bool          # False si date_iso no trae día (p.ej. solo año o año-mes)
    saints_of_day: list[str]     # advocaciones registradas para esa fecha (vacío si no hay entrada)
    matched_token: Optional[str] # el token del nombre que coincidió, si lo hubo
    coincide: Optional[bool]     # None si no se pudo evaluar (sin fecha completa o sin nombre)


def parse_month_day(date_iso: Optional[str]) -> Optional[tuple[int, int]]:
    """
    Extrae (mes, día) de un date_iso tipo GRAMPS ('YYYY-MM-DD').
    Devuelve None si la fecha no trae día (formatos 'YYYY' o 'YYYY-MM').
    """
    if not date_iso:
        return None
    parts = date_iso.split("-")
    if len(parts) != 3:
        return None
    try:
        month, day = int(parts[1]), int(parts[2])
    except ValueError:
        return None
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    return month, day


def santoral_key(month: int, day: int) -> str:
    return f"{month:02d}-{day:02d}"


def build_baptism_date_map(gramps_db) -> dict[str, str]:
    """
    Construye {person_gramps_id: date_iso} para todos los eventos de tipo
    'Baptism' con fecha completa (día conocido).

    Recibe un GrampsDB (ver modules/shared/gramps_parser.py) en vez de los
    dicts 'ext' ya proyectados (to_persons_ext/to_families_ext), porque esos
    dicts solo conservan el año de bautismo, no la fecha completa —
    necesaria aquí para el cotejo día/mes con el santoral.
    """
    result: dict[str, str] = {}
    for ev in gramps_db.events.values():
        if ev.type != "Baptism":
            continue
        if parse_month_day(ev.date_iso) is None:
            continue
        person = gramps_db.persons.get(ev.subject_handle)
        if person is None:
            continue
        result[person.id] = ev.date_iso
    return result


def check_name_against_santoral(full_name: str, date_iso: Optional[str]) -> SantoralMatch:
    """
    Compara los nombres de pila extraídos de `full_name` contra el santoral
    del día indicado por `date_iso`.

    No afirma nada cuando la fecha está incompleta o no hay entrada en la
    tabla para ese día — en ambos casos coincide=None, nunca False, para no
    sugerir una anomalía donde solo hay falta de datos.
    """
    month_day = parse_month_day(date_iso)
    if month_day is None:
        return SantoralMatch(has_full_date=False, saints_of_day=[], matched_token=None, coincide=None)

    key = santoral_key(*month_day)
    saints = SANTORAL.get(key, [])
    if not saints:
        return SantoralMatch(has_full_date=True, saints_of_day=[], matched_token=None, coincide=None)

    given_tokens = extract_given_name_tokens(full_name)
    if not given_tokens:
        return SantoralMatch(has_full_date=True, saints_of_day=saints, matched_token=None, coincide=None)

    normalized_saints = {normalize_santoral_key(s) for s in saints}
    for token in given_tokens:
        if _normalize_given_name(token) in normalized_saints:
            return SantoralMatch(has_full_date=True, saints_of_day=saints, matched_token=token, coincide=True)

    return SantoralMatch(has_full_date=True, saints_of_day=saints, matched_token=None, coincide=False)

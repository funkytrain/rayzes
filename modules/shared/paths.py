"""
Rutas de datos de Rayzes — único punto de definición.

Antes unos módulos usaban `Path("data")` (relativa a la carpeta desde la que
se lanzaba Streamlit) y otros una ruta absoluta calculada desde __file__. Si
se arrancaba la app desde otra carpeta, los datos quedaban repartidos en dos
sitios. Todas las rutas son ahora absolutas y parten de la raíz del proyecto.
"""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"

# Subcarpetas
HISTORICAL_DIR = DATA_DIR / "historical"
RAG_INDEX_DIR = DATA_DIR / "rag_index"
BACKUPS_DIR = DATA_DIR / "backups"
TMP_DIR = DATA_DIR / "tmp"            # copias temporales del árbol para Testigos

# Ficheros de decisiones y resultados del usuario
CONFIRMED_LINKS_FILE = DATA_DIR / "confirmed_links.json"
NOTE_CATEGORY_OVERRIDES_FILE = DATA_DIR / "note_category_overrides.json"
EN_GRAMPS_OVERRIDES_FILE = DATA_DIR / "en_gramps_overrides.json"
ARCHIVE_FINDINGS_FILE = DATA_DIR / "archive_findings.json"
FAMILY_COMPLETION_RESULTS_FILE = DATA_DIR / "family_completion_results.json"
IDENTITY_RESOLUTION_FILE = DATA_DIR / "identity_resolution_results.json"
REJECTED_CANDIDATES_FILE = DATA_DIR / "rejected_candidates.json"
RECORD_DATES_FILE = DATA_DIR / "gen_record_dates.json"
DISMISSED_INCONSISTENCIES_FILE = DATA_DIR / "dismissed_inconsistencies.json"
RESEARCH_TASKS_FILE = DATA_DIR / "research_tasks.json"
MEDIA_LINKER_REGISTRY_FILE = DATA_DIR / "media_linker_registro.json"
LLM_SETTINGS_FILE = DATA_DIR / "llm_settings.json"

# Árbol GRAMPS por defecto de Testigos
DEFAULT_GRAMPS_FILE = DATA_DIR / "data.gramps"

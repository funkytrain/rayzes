# Rayzes — Genealogical Analysis Platform

> *"Por sus rayzes e antigua descendencia es conocido."*

A web-based genealogical research platform for analyzing witness/godparent networks and consanguinity patterns in historical records. Built with Python and Streamlit, it processes GRAMPS data and provides interactive visualizations, statistical analysis, and exportable reports.

Data can be loaded in two ways: by uploading a **GRAMPS XML file** (`.gramps`) exported from the desktop app, or by connecting directly to a **Gramps Web API** instance — so if you run Gramps Web on a home server or NAS, Rayzes can pull your latest tree with no manual export step.

---

## Table of Contents

- [Overview](#overview)
- [Data Sources](#data-sources)
  - [File upload (GRAMPS XML)](#file-upload-gramps-xml)
  - [Gramps Web API](#gramps-web-api)
- [Modules](#modules)
  - [General (Tree Overview & Data Quality)](#general-tree-overview--data-quality)
  - [Testigos (Witness & Godparent Analysis)](#testigos-witness--godparent-analysis)
  - [Consanguinidad (Consanguinity & Inbreeding Analysis)](#consanguinidad-consanguinity--inbreeding-analysis)
  - [ADN & Genetics](#adn--genetics)
  - [Migration Intelligence](#migration-intelligence)
  - [Family Completion Engine](#family-completion-engine) *(includes manual Candidate Identification)*
  - [Investigación — Research Agenda, Archive Search & Research Diary](#investigación--research-agenda-archive-search--research-diary)
  - [Export to GRAMPS (Write-back & API Sync)](#export-to-gramps-write-back)
  - [AI Genealogy Assistant (RAG)](#ai-genealogy-assistant-rag)
  - [Vincular Imágenes (Ecclesiastical Image Linker)](#vincular-imágenes-ecclesiastical-image-linker)
- [AI Integration across modules](#ai-integration-across-modules)
- [Getting Started](#getting-started)
  - [Interface and theme](#interface-and-theme)
- [Data Format](#data-format)
- [Tech Stack](#tech-stack)

---

## Overview

Rayzes is designed for genealogical researchers who need to go beyond basic family tree visualization. It is particularly useful for studying:

- **Compadrazgo networks**: Who were the godparents in a community, how often did they appear, and which families did they connect?
- **Genetic relatedness**: How inbred were historical populations, and which couples shared common ancestors?

All analysis is performed in-browser with no backend server required. A **language selector** (English / Spanish) is available at all times in the sidebar, together with an icon-based section menu (see [Interface and theme](#interface-and-theme)).

---

## Data Sources

Rayzes supports two data sources that coexist seamlessly. Both produce an identical internal data model — every module works the same way regardless of which source is active.

### File upload (GRAMPS XML)

Upload a `.gramps` file exported from the GRAMPS desktop application. This is the classic workflow: export → upload → analyse. The uploaded file is shared across all modules for the duration of the session.

### Gramps Web API

Connect Rayzes directly to a **[Gramps Web](https://www.grampsweb.org/)** instance (self-hosted on a NAS, home server, or VPS). When connected, all modules read data live from the API — no manual export or upload needed.

**How to connect:**

1. Open the **🌐 Gramps Web API** expander in the sidebar (collapsed by default, between the file upload widget and the module selector)
2. Enter the server URL (e.g. `http://192.168.1.x:5000` or your public domain)
3. Enter your Gramps Web username and password
4. Click **Connect**

A green status indicator (`🟢 API: <url>`) confirms the connection. All modules switch to the API source automatically. To return to file-upload mode, click **Disconnect**.

**Security notes:**

- The password is deleted from memory immediately after the authentication token is obtained — it is never stored in session state
- The Bearer token lives in browser memory only and is never written to disk
- The access token is renewed automatically with Gramps Web's refresh token shortly before it expires; if renewal fails, Rayzes disconnects cleanly and asks you to connect again

**Keeping Gramps Web in sync with Gramps Desktop:**

Gramps 6.0+ includes an official **[Sync addon](https://www.grampsweb.org/administration/sync/)** that pushes changes from the desktop app to Gramps Web. Install it via the GRAMPS Plugin Manager, configure it with your server URL and credentials, and run a sync after every editing session. Rayzes will then see your latest data on the next connection.

---

## Screenshots

| Map — Geographic connections | Social Network Graph |
|---|---|
| ![Map](screenshots/map.png) | ![Graph](screenshots/graph.png) |

| Top Witnesses | Confirm Identity Matches |
|---|---|
| ![Top Witnesses](screenshots/top%20witnesses.png) | ![Confirm Matches](screenshots/confirm%20matches.png) |

| Tree Endpoints | Interactive Pedigree | Historical Context |
|---|---|---|
| ![Tree Endpoints](screenshots/tree%20endpoints.png) | ![Interactive Pedigree](screenshots/interactive%20pedigree.png) | ![Historical Context](screenshots/historical%20context.png) |

---

## Modules

### General (Tree Overview & Data Quality)

This module provides four analytical sub-pages that work directly from the GRAMPS family tree data, focusing on data quality, temporal extremes, historical enrichment, and naming patterns. It is the natural entry point for any research session.

---

#### Extremos del árbol — Tree Endpoints

Identifies the genealogical and chronological extremes of the tree:

- **Leaf nodes**: Individuals with no known parents, representing the current research frontier
- **Research feasibility**: For each leaf node, estimates how likely it is that further ancestors can be found, based on estimated parent birth year, known location, and available record coverage
- **Record date ranges**: Allows the user to define the available parish record coverage per place (stored persistently in `data/gen_record_dates.json`), so feasibility estimates reflect actual archival reality
- **Auto-fill from sources**: Extracts start dates for baptism, marriage, death, and confirmation registers directly from the GRAMPS sources, using a keyword-based classifier that recognises common title prefixes (LB, LM, LD, LC) as well as free-text equivalents in any language. Only fills empty fields; does not overwrite manually entered values
- **Parish browser**: An expandable panel lists all sacramental registers found in the sources for each location in the table — parish name, register type, and year range — so the user can see at a glance which parish to search when a location had more than one
- **Confirmation column**: Tracks earliest available confirmation records alongside baptism, marriage, and death
- **Birth year inference**: When a leaf individual has no recorded birth or baptism year, the system estimates it from the birth years of their oldest known children or grandchildren, using the tree's own parent-age statistics
- **Birth place inference**: When no birth place is recorded, the most frequent birth/baptism place among the individual's children is used as a working hypothesis (clearly labelled in the table)
- **Column order persistence**: The column arrangement in the leaf table is preserved across saves
- **Ancestor highlighting**: A reference person selector lets the user choose any individual in the tree; their direct ancestors and siblings of those ancestors are highlighted in red in both the feasibility summary tables

---

#### Inconsistencias — Data Inconsistency Detector

Automatically scans the entire family tree for logical and biological inconsistencies, grouped into five categories:

**A — Problematic Children**
- Siblings born less than 9 months apart
- Possible twin births (same year, not annotated as twins in notes)
- Parent too old at time of child's birth (relative to P95 of the tree)
- Child born before parent

**B — Marriage Anomalies**
- Marriage at an unusually young age (below tree's own P5)
- Marriage at an unusually advanced age (above tree's own P95)
- Extreme age gap between spouses (>30 years)

**C — Chronological Inconsistencies**
- Death year before birth year
- Dates set in the future (after the current year)
- Marriage recorded before a spouse's birth
- Posthumous child (born more than 1 year after father's death)
- Premarital birth (born more than 1 year before parents' marriage)

**D — Biological Impossibilities**
- Duplicate events (two recorded births or two deaths for the same person)
- Circular ancestry (a person appears as their own ancestor in the pedigree graph)

**E — Onomastics (orientative only)**
- Baptismal first name does not match the liturgical calendar (santoral) for that day — see [Naming patterns](#patrones-onomásticos--naming-patterns) below for the full explanation of this feature and its deliberate limitations. Always shown at **info** severity, never `warning`/`error`: a non-match is not evidence of a genealogical problem, only a data point worth a second look.

Detection thresholds are derived automatically from the tree's own statistics (P5/P95 percentiles for marriage and parenthood ages), so the analysis adapts to the demographic profile of each dataset.

Each inconsistency is classified with a severity level: **error** (biological impossibility), **warning** (statistically anomalous), or **info** (plausible but noteworthy, orientative).

**Dismissal system**: Any inconsistency can be individually dismissed — marked as a known false positive that should not reappear in future sessions. Dismissed items are stored persistently in `data/dismissed_inconsistencies.json` and are shown in a collapsible section at the bottom of the page, where they can be restored at any time. The CSV export only includes active (non-dismissed) inconsistencies.

---

#### Contexto histórico — Historical Context

Enriches genealogical research by linking the life events of individuals and families to the historical events of the municipalities where they lived.

**Place management tab:**

Upload a JSON file containing historical events for any municipality present in the tree. Each file follows a simple structure:

```json
{
  "place": "Orihuela",
  "events": [
    { "year": 1521, "month": null, "description": "Germania revolt." },
    { "year": 1648, "month": 6, "description": "Plague epidemic." }
  ]
}
```

- `year`: event year (required)
- `month`: event month, 1–12 (optional)
- `description`: free-text description (required)

Uploading a new file for a place that already has data **merges** the events rather than replacing them: new events are appended and exact duplicates (same year and description) are discarded. The merged set is re-sorted chronologically. To start from scratch, use the delete button for that place before uploading.

The management panel lists all municipalities extracted from the tree, showing how many historical events are loaded for each and providing a delete button to remove data for a specific place.

**Timeline tab:**

Select an individual or a family from the tree. The app automatically identifies which loaded municipalities are linked to that person or family (from their birth, baptism, marriage, death, and children's events) and builds a chronological timeline interleaving:

- 🔵 **Personal events**: birth, baptism, marriage, birth of each child, death, and any other recorded events
- 📜 **Historical events**: events from the matched municipalities

For each historical event, if the individual has a known birth year, the approximate age at the time of the event is shown inline — e.g. *"Luis López was ~11 years old when this happened"*.

The timeline is scoped to a relevant window: it starts **10 years before the individual's birth** (to provide contextual lead-in) and ends at the last recorded personal event. Historical events outside this window are omitted.

The full timeline can be exported to CSV.

**🤖 AI Historical Summary** *(requires local LLM)*: after the timeline, an expandable panel lets you optionally upload one or more historical PDF or TXT documents about the municipality (e.g. local history books, parish records transcriptions). The AI assistant generates a contextualised narrative of the individual's or family's life, weaving together their personal events with the historical events from the documents. The LLM configuration (URL, model, and inference parameters) is shown directly in the sidebar when this sub-page is active.

---

#### Patrones onomásticos — Naming Patterns

Measures, **within the loaded tree itself**, how often the classic Spanish naming tradition holds: 1st son named after the paternal grandfather, 2nd son after the maternal grandfather, 1st daughter after the paternal grandmother, 2nd daughter after the maternal grandmother.

Unlike a fixed rule of thumb, this page deliberately does **not** assume the tradition applies at any particular rate — historical demography research shows its prevalence varied enormously by region, era, and social class, and there is no single documented percentage that generalises across Spanish parish records. Instead, the page:

- Reconstructs, for every family with two known generations of ancestry, whether each child's given name(s) — including compound names, e.g. *"María Petronila"* or *"Pedro Joseph"* — match the corresponding grandparent, using historical spelling normalisation (Joseph↔José, Ysabel↔Isabel, Cathalina↔Catalina, and similar variants common in 16th–19th century Spanish records)
- Groups the results **by region** (the child's birth/baptism place)
- Only reports a compliance rate for a region once it has enough evaluable cases (configurable minimum, default 8) — below that threshold it explicitly says so instead of guessing, and unknown grandparents are excluded from the denominator rather than counted as a broken pattern

**Sidebar control**: minimum number of cases required before a regional rate is shown (3–50, default 8).

**Output**: a global summary (total evaluable cases and overall compliance rate for the loaded tree) plus a sortable table of region × pattern × case count × compliance rate, ordered by sample size so the most statistically meaningful rows are easiest to spot.

> **Note:** measured rates vary widely between real trees and regions — in internal testing against a real multi-parish dataset, the overall rate was around 27%, with individual region/pattern combinations ranging from roughly 12% to 78% depending on sample size. This is expected: it reflects genuine historical variation, not a bug in the detector.

---

### Testigos (Witness & Godparent Analysis)

This module analyzes the role of witnesses and godparents (padrinos/madrinas) across baptism and marriage records. It includes 14 pages.

If a `.gramps` file is already loaded in any other section, Testigos picks it up automatically — no re-upload is needed when switching sections.


---

#### Explorar — Event Explorer

Search and filter the full event dataset. Filter by witness name, event type (baptism, marriage, etc.), location, and year range. Inspect individual records and see which witnesses appear in each event.

---

#### Mapa — Geographic Map

Visualize witness activity and migration on an interactive map. Supports **9 map modes**:

- **Hotspots**: Heatmap of event density by location
- **Connections**: Lines between places where the same witness appeared
- **Migrations**: Arrows indicating directional movement over time
- **By family**: Events grouped and colored by family surname
- **Timeline**: Animated map showing how activity shifted over the years
- **Clusters**: Geographic clustering of events
- **Radius**: Witness activity radius estimation
- **Comparison**: Side-by-side geographic comparison between witnesses
- **Influence zones**: Voronoi-based territory mapping per witness

---

#### Grafo — Social Network Graph

An interactive network graph where nodes are witnesses and edges represent co-appearances in events. Highlights:

- **Bridge witnesses**: People whose removal would disconnect parts of the network (high betweenness centrality)
- **Clusters**: Communities of witnesses that frequently collaborated
- Node sizing and coloring by event count or centrality score
- Filter by minimum edge weight or family

---

#### Timeline — Chronological View

An interactive chronological strip showing witness activity across time. Zoom in to specific decades, filter by witness or family, and inspect individual events by hovering.

---

#### Superpadrinos — Top Witnesses

Ranks witnesses by total number of events. For each top witness, shows:

- Full event timeline
- Families they most commonly served
- Geographic reach
- Years active and longevity score
- Activity trend (increasing, decreasing, or stable)

---

#### Notas — Event Notes Browser

Browse and filter the notes attached to events in the GRAMPS database. Supports manual **category overrides** to reclassify notes. Categories include things like occupation references, health records, social status markers, and more.

---

#### Análisis — Statistical Analysis

A deep-dive analytics page covering:

- **Timeline analysis**: Events per year with trend lines
- **Family pattern analysis**: Which families used the same godparents repeatedly
- **Endogamy score**: How closed the witness network is (percentage of internal vs. external connections)
- **Surname timeline**: Track how family surnames appear and disappear as witnesses over generations
- **Birth order and prestige**: Correlation between a child's birth order and the social standing of their chosen godparent
- **Stability vs. mobility**: Geographic mobility index for each witness

---

#### Identidad bayesiana — Bayesian Identity Resolution

Uses a Bayesian scoring model to compute the probability that two witness records refer to the same individual. The score combines:

- **Name similarity** (fuzzy string matching via rapidfuzz + jellyfish)
- **Temporal overlap**: Are the active years compatible?
- **Geographic proximity**: How close were the events in space?
- **Family overlap**: Did they appear for the same families?

Results are ranked by probability. High-confidence matches can be confirmed directly from this page.

---

#### Confirmar coincidencias — Confirm Identity Matches

When the same person appears under slightly different name spellings, this page presents candidate pairs for user review. For each candidate pair, you can:

- **Confirm**: Mark two records as the same person
- **Reject**: Mark them as distinct
- Confirmations are saved persistently to `data/confirmed_links.json` and propagate throughout all other pages

---

#### Pendientes — Pending Cases

Shows all witness records that have not yet been confirmed or rejected. Useful as a work queue to ensure no ambiguous identity cases go unresolved before exporting a final report.

---

#### Trayectoria vital — Life Trajectory

For a selected witness, reconstructs a probable life trajectory:

- Estimated birth and death year range
- Map of locations visited over their lifetime
- Events annotated on a personal timeline
- Family connections discovered through godparent appearances

---

#### Posibles familiares — Possible Relatives by Surname Coincidence

Detects events where a confirmed witness shares a surname with the event subject, flagging them as possible relatives for further study. The scoring model accounts for:

- **Surname position**: paternal (1st) vs. maternal (2nd) surnames are weighted differently — in Spanish records witnesses can be grandparents or uncles, so the maternal surname of a witness may match the paternal surname of the subject
- **Surname frequency**: hyper-frequent surnames (García, López, Smith…) receive a penalty, reducing false positives
- **Presence in the GRAMPS tree**: witnesses found in the family tree receive a score boost; those with a confirmed kinship path receive a larger one
- **Fuzzy matching**: historical spelling variation is handled with an 82 % similarity threshold via rapidfuzz

**Surname systems supported** (selectable in the sidebar):

| Code | System | Key characteristic |
|------|--------|--------------------|
| `es` | Spanish | Two surnames, paternal + maternal (weight 1.0 / 0.75) |
| `pt` | Portuguese | Two surnames, historical maternal-paternal order |
| `en` | English / Anglo-Saxon | Single patrilineal surname |
| `fr` | French | Single surname with noble particles (de, du, de la…) |
| `de` | German / Dutch | Single surname with particles (von, van, zu…) |
| `it` | Italian | Single surname with particles (di, del, della…) |
| `ar` | Arabic | Patronymic chain (ibn/bint); compared by chain position |
| `ru` | Russian / Slavic | Gendered endings normalised to root for comparison |
| `zh` | Chinese / Korean / Vietnamese | Surname first; heavily penalised due to limited repertoire |

Results are presented across four tabs:

- **Candidate list**: full sortable table with surname, position, similarity score, confidence level, GRAMPS ID (when found in tree), and inferred kinship relationship
- **By witness**: aggregated view showing how many distinct families each witness shares a surname with, and their maximum confidence level
- **By surname**: aggregated view showing which surnames produce the most coincidences, useful for spotting dominant family networks
- **Review**: a work queue for confirming or discarding each candidate; decisions are saved persistently to `data/confirmed_links.json`

Confidence levels:

- 🟢 **High**: rare surname + positional match + witness found in tree
- 🟡 **Medium**: moderate surname + correct positional match
- 🟠 **Low**: frequent surname or secondary-position coincidence
- 🔴 **Very low**: hyper-frequent surname with no additional evidence

Results can be exported to CSV.

**Relationship type on confirmation**: when confirming a candidate as a genuine relative in the Review tab, an optional dropdown lets you record *what kind* of relationship it is (maternal/paternal uncle-aunt, maternal/paternal grandparent, cousin, other). This is entirely optional and never blocks confirmation.

**🧭 Local godparent pattern** *(expander at the top of the Review tab)*: once enough relationships have been annotated with a type **in the same region** (configurable minimum, default 8), the page reports the empirically most common relationship type for that region — e.g. *"In Orihuela, when the witness shares a surname in this position, 65% of confirmed cases turned out to be: maternal uncle/aunt (based on 12 confirmations)"*. Like the naming-pattern feature above, this is measured from your own confirmations in this tree, never assumed — regions with too few annotated confirmations show no suggestion rather than an unreliable one.

---

#### Resolución árbol–testigos — Tree–Witness Identity Resolution

Unified page that systematically crosses **every canonical witness** in the dataset against **every person in the GRAMPS family tree**, producing a prioritised work queue of candidate pairs. This page replaces and extends the former "Testigos en árbol" page, incorporating its family-tree detail view into the same workflow.

**Candidate generation**

A three-stage filter eliminates irrelevant pairs before any expensive computation:

1. **Name pre-filter**: a token inverted index (token → list of GRAMPS persons) limits candidates to individuals who share at least one significant name token with the witness. A fuzzy similarity check (rapidfuzz `token_sort_ratio`, threshold configurable via sidebar, default 65 %) eliminates low-quality matches. This step alone reduces the candidate set from millions of pairs to a few thousand.
2. **Temporal filter**: the person must have at least one known year (birth, baptism, or death) that falls within the witness's activity window ± a configurable time window (default ±50 years).
3. **Geographic filter**: if both the witness and the person have location data, the Haversine distance must be within a configurable radius (default 150 km). Pairs where location data is missing for either side are never discarded (neutral).

**Scoring**

Each surviving candidate pair is scored with `bayesian_identity_probability()` — the same four-factor model (name similarity, temporal overlap, geographic proximity, family overlap) used elsewhere in the Testigos module.

**Results**

Pairs are sorted by recommendation tier then by probability:
- 🟢 **Auto-merge** (≥ 95 %): strong evidence for the same person
- 🟡 **Review** (70–95 %): likely the same person, user confirmation recommended
- 🔴 **Different** (< 70 %): probably distinct individuals

**Detail panel** (select any row):

- Two-column comparison: witness data (name variants, activity years, places) vs. tree person data (GRAMPS ID, birth/death, places)
- **Full person record**: expandable panel showing parents, spouses, children, and GRAMPS notes for the candidate person — the same detail previously available in the "Testigos en árbol" page
- **Kinship links**: automatic detection of up to 2nd-degree kinship between the candidate person and the subjects of the events where the witness appeared (e.g. "godfather of Juan García", "father-in-law of Ana López") — sourced from both the GRAMPS tree and event notes
- Bar chart of `feature_contributions` broken down by factor (name, temporal, geographic, social)
- Explanation text from the Bayesian model
- **Confirm** button → writes to `data/confirmed_links.json` via `ConfirmedLinksStore.link_to_gramps()`
- **Discard** button → records the rejection; the pair is removed from the active list and shown in a collapsible "Discarded" section with a **Restore** button to undo the decision

**Confirmed panel**: a collapsible section at the bottom lists all confirmed witness–person links with their full person record and a **Revert** button to undo the confirmation.

**Sidebar controls**: minimum name similarity (%), temporal window (years), geographic radius (km). Results can be saved to `data/identity_resolution_results.json`.

The underlying engine lives in `modules/testigos/identity_resolution.py`, a pure-function library (no Streamlit) that can be called independently from any other module.

---

#### Informe — Report Export

Generates a narrative report for a selected witness or the full dataset. Export formats include:

- **HTML**: Formatted printable document with embedded charts
- **Markdown**: Plain-text structured summary
- **JSON**: Machine-readable data export

Reports include event tables, geographic summaries, family connections, and network statistics.

---

### Consanguinidad (Consanguinity & Inbreeding Analysis)

This module computes genetic relatedness metrics from the family tree. It parses the full pedigree from the GRAMPS file and runs graph-based algorithms to find relationships and inbreeding.

---

#### Inbreeding Coefficient (F)

Calculates the **Wright inbreeding coefficient (F)** for any individual in the tree. F measures the probability that both alleles at a random locus are identical by descent. The algorithm:

1. Builds a directed ancestor graph from the GRAMPS pedigree
2. Finds all paths between parents through common ancestors
3. Sums contributions from each common ancestor, weighted by path length and the ancestor's own F

Results are displayed per person with their ancestors' contribution breakdown.

---

#### Kinship Coefficient (Φ)

Computes the **kinship coefficient (Φ)** between any two selected individuals. Φ is the probability that a random allele drawn from each person is identical by descent. Φ is then converted to **coefficient of relationship (r)** for an intuitive relatedness percentage.

---

#### Relationship Classification

Given two individuals, the module classifies their relationship using both:

- **Kinship-based heuristics**: Φ thresholds for parent/child, full sibling, half-sibling, first cousin, etc.
- **Path distance heuristics**: Generational distance through the common ancestor graph

For complex pedigrees, both methods are shown and reconciled.

---

#### Consanguineous Couples

Scans all couples in the family tree and identifies pairs who are genetically related. For each consanguineous couple:

- Displays their kinship coefficient and relationship classification
- Shows the common ancestor(s) with full path
- Renders an interactive Pyvis graph of the connecting pedigree subgraph
- Sortable by F value, time period, or location

---

#### Common Ancestor Finder

Given two individuals, finds **all common ancestors** and the shortest paths through the pedigree connecting them. Results include:

- Ancestor name, GRAMPS ID, and birth/death dates
- Generation distance from each of the two individuals
- Contribution to total kinship

---

#### Pedigree Collapse Analysis

Identifies individuals who appear **more than once** in a pedigree (i.e., who are both paternal and maternal ancestors). This "pedigree collapse" is a direct consequence of consanguineous marriages in earlier generations. The page shows:

- Repeated ancestor list with frequency count
- Timeline of when pedigree collapse increased or decreased in the lineage

---

#### Interactive Pedigree Visualization

Three Pyvis-rendered interactive graph views:

- **Subtree view**: Expand an individual's ancestor tree up to N generations
- **Relationship view**: Show the pedigree subgraph connecting two specific people
- **Inbreeding colormap**: Color all individuals in the tree by their F value (gradient from white to red)

---

#### Historical Inbreeding Trends

A time-series chart of average inbreeding coefficient per generation or per decade, computed across all individuals with known birth years. Useful for identifying historical periods of increased endogamy.

---

#### Geographic Ancestor Distribution

Maps the birthplaces of an individual's ancestors across generations. Color-coded by generation depth, with lines connecting parent–child locations to reveal geographic origins and migration chains.

---

### ADN & Genetics

This module applies population genetics concepts to the GRAMPS pedigree, bridging genealogical research with modern genetic genealogy. It comprises three sub-pages accessible as tabs.

---

#### Fundadores — Founder Analysis

Identifies the **genealogical founders** of the tree: individuals with no known parents who appear as root nodes in the ancestor graph. For each founder, the module computes how much of the genetic material of any selected individual (or the whole pedigree) can be traced back to that founder.

**Individual view**: select any person in the tree and compute their founder contributions. Each founder's contribution is calculated by summing `0.5^(path_length − 1)` over all independent paths through the pedigree (accounting for pedigree collapse). Results include:

- An interactive pie chart showing the proportional contribution of each founder, plus an "unknown" slice representing ancestry not yet accounted for in the tree
- A sortable table with founder name, GRAMPS ID, and contribution percentage
- CSV export

**Pedigree-wide view**: runs the founder analysis across every non-founder individual in the tree and aggregates per-founder statistics:

- Number of descendants
- Average and maximum contribution across all descendants
- CSV export of the complete table

---

#### ADN compartido — Shared DNA Prediction

Predicts the expected shared DNA (in centimorgans, cM) between any two individuals in the tree, using the **Shared cM Project 4.0** reference data.

**How it works**:

1. Computes the **kinship coefficient (Φ)** between the two selected individuals using the full pedigree graph (identical to the algorithm used in the Consanguinity module)
2. Converts Φ to the **coefficient of relationship (R = 2Φ)**
3. Classifies the relationship by tracing direct ancestry paths and finding common ancestors, then mapping generational distances to a relationship category
4. Looks up the corresponding cM range (minimum, average, maximum) from the Shared cM Project 4.0 table

**Relationship categories supported** (16 total):

| Category | Avg. cM |
|---|---|
| Parent — Child | 3 479 |
| Full sibling | 2 543 |
| Half sibling / Grandparent | ~1 760 |
| Aunt/Uncle | 1 741 |
| Great-grandparent | 881 |
| 1st cousin | 866 |
| 1st cousin once removed | 433 |
| 2nd cousin | 229 |
| 3rd cousin | 74 |
| 4th cousin | 35 |
| Distant relative | ~12 |

Results display:
- Three metrics: Φ, R, and the classified relationship label
- A bar chart showing min/avg/max cM range
- A warning if no common ancestors were found in the tree (meaning the estimate relies solely on the kinship coefficient with no pedigree path confirmation)
- An expandable full reference table with all 16 relationship categories

> **Note:** Predictions assume a complete and accurate pedigree. Incomplete trees will underestimate kinship and produce lower cM ranges than actual DNA tests would show.

---

#### Línea materna / paterna — Matrilineal & Patrilineal Lineage Tracing

Traces the unbroken **maternal line** (mother → maternal grandmother → maternal great-grandmother…) or **paternal line** (father → paternal grandfather…) for any selected individual. These correspond to the genetic lines transmitted via mitochondrial DNA (mtDNA) and the non-recombining Y chromosome (Y-DNA) respectively.

For each line, the module provides:

- **List of ancestors** in order, with name, GRAMPS ID, birth year, and birth place
- **Generation count** (how far back the line extends before hitting a missing parent or unknown sex)
- **Stop reason**: why the trace ended
  - *No parent recorded*: the furthest-back ancestor has no parents in the tree
  - *Sex unknown*: the trace hit an individual whose sex is not recorded in GRAMPS, breaking the line
  - *Maximum depth reached*: the configurable generation limit was hit (default 20, adjustable in the sidebar up to 20)

**Visualizations**:

- **Timeline chart**: plots birth years along the line, generation by generation, so gaps and temporal jumps are immediately visible
- **Geographic map** (OpenStreetMap): renders each ancestor as a point with generation-indexed coloring, connected by lines in chronological order — useful for tracking migration patterns along a single lineage

**Sidebar control**: a global **max generations** slider (3–20, default 12) applies to all three sub-pages, controlling the depth of ancestor graph traversal.

---

### Migration Intelligence

This module traces how surnames and ancestral lineages moved across geography and time. It processes all individuals in the GRAMPS tree who have a known birth or baptism year and a geocoded place, and builds period-by-period migration trajectories.

---

#### Tab A — By Surname

Select one or more surnames to visualise their geographic trajectory. For each surname, the module:

1. Collects all tree members bearing that surname (first surname, normalised) who have known coordinates and year
2. Groups them into configurable time periods (10–100 years, default 25)
3. Computes the **geographic centroid** of each period (mean lat/lon of all individuals in that slot)
4. Draws lines connecting consecutive centroids on an OpenStreetMap base map
5. Sizes each point proportionally to the number of people it represents

**Distance table**: below the map, a summary table shows for each selected surname the total distance travelled (sum of Haversine distances between consecutive centroids), average speed in km/year, number of periods, and total time span.

**Historical correlation**: if historical event data has been loaded in the General → Historical Context sub-page, the app displays the events recorded for each place during the corresponding period — letting the researcher connect demographic movements with droughts, plagues, wars, or administrative changes.

**Spelling variant detection**: surnames that differ from a selected one by ≤ 2 characters (Levenshtein distance) are flagged with a warning, prompting the user to add the variants to the filter.

**Dispersion and unrelated-branch analysis**: for every selected surname the module automatically evaluates whether all its bearers in the tree plausibly belong to the same family line, or whether the surname is common enough that different, unconnected families share it:

- **Geographic clustering**: individuals are grouped into geographic clusters (greedy algorithm, 80 km radius). Surnames whose clusters are more than 300 km apart trigger an alert.
- **Family connectivity check**: for each pair of clusters, the app searches the GRAMPS family records for any parent–child or spousal link that bridges the two groups. If no such link is found, the clusters are declared unconnected.
- **Severity levels**:
  - ⛔ **Likely unrelated** — high dispersion + no family link detected between distant groups. The alert names each unconnected pair ("Sevilla (12 persons) ↔ Burgos (5 persons): no family relationship detected") and recommends analysing each group separately.
  - ⚠️ **Review recommended** — high dispersion but at least one family link bridges the clusters. The movement may reflect genuine migration, but manual verification is advised.
  - No alert — dispersion is within normal migration range.

---

#### Tab B — By Lineage

Select any individual in the tree and a generation depth (2–12). The module traces all direct ancestors up to that depth who have geocoded birthplaces and renders them on an interactive map:

- Points are **colour-coded by generation** (same palette as the Consanguinity geographic view, imported from the shared `geo_viz` module)
- **Directional arrows** connect parent and child locations, oriented according to the true geodesic bearing
- If historical event data is loaded, **orange dots** are overlaid on each ancestor's location marking events from that place and era, with the description shown on hover
- A **CSV download** exports the full ancestor list with name, generation, place, and coordinates (ancestors without coordinates are included with empty lat/lon fields)

---

### Family Completion Engine

This module covers two complementary approaches to finding missing parents in pre-modern genealogical records: a **manual mode** for investigating a specific case step by step, and a **batch engine** that automates the search across the entire tree.

---

#### Identificación de candidatos — Candidate Identification (manual mode)

Addresses a common problem in 16th–18th century records: marriages that do not record the parents of the contracting parties. When several individuals share the same name and approximate age, this sub-page provides a systematic, probabilistic framework for ranking them as candidates.

**The core hypothesis**: witnesses tend to repeat across events within the same social and family circle. If a witness at the mystery marriage also appears at the baptism of candidate A (or at the baptism or marriage of A's siblings), that is evidence that A is the individual being sought.

**Candidates are entered manually** — they are not required to be in the GRAMPS tree. For each candidate you can provide:

- Name and surnames
- Baptism year and place
- Baptism witnesses (free text, one per line)
- Any number of siblings, each with:
  - Name, baptism year, baptism place, and baptism witnesses
  - Marriage year, marriage place, and marriage witnesses

**Target marriage** is selected directly from the loaded GRAMPS tree. The app automatically extracts the witnesses recorded in the XML for that event.

**Typical marriage age** is computed dynamically from the tree itself — the mean and standard deviation of actual marriage ages for individuals in a matching time window and geographic area around the target event. If the local sample is too small (< 5 individuals), the window expands automatically (±30 → ±60 → ±120 years) with a note in the UI.

**Scoring model — six factors** combined via Bayesian likelihood ratios with a uniform prior over all candidates:

| Factor | Default weight | Description |
|--------|---------------|-------------|
| F1 — Own baptism witnesses | 35 % | Witness overlap between target marriage and candidate's own baptism |
| F2 — Siblings' baptism witnesses | 20 % | Overlap using the union of witnesses from all siblings' baptisms |
| F3 — Siblings' marriage witnesses | 15 % | Overlap using witnesses from siblings' marriages |
| F4 — Temporal coherence | 15 % | Gaussian score: how close the baptism year is to the expected year (target year − typical age) |
| F5 — Geographic coherence | 10 % | Exponential decay on Haversine distance between baptism place and marriage place |
| F6 — Candidate surname in witnesses | 5 % | Fraction of target witnesses who share a surname with the candidate |

Factors for which no data has been entered score `None` and do not penalise the candidate — their weight is redistributed proportionally among the active factors.

**Witness matching supports two match types**:

- **Full-name match**: fuzzy `token_sort_ratio` ≥ configurable threshold (default 80 %). Contributes 1.0 to the overlap coefficient. Displayed as `A ↔ B (score%)`.
- **Surname-only match**: triggered when the full-name match fails but the surname tokens match with ratio ≥ 85 %. The contribution is weighted by *surname rarity*:
  - Hyperfrequent surnames (García, López, Fernández, Pereira, etc.) → rarity **0.15** → contribution ~0.07 (nearly negligible)
  - Rare surnames with insufficient context (< 10 names in pool) → rarity **0.70** → contribution ~0.32 (moderate evidence — likely a sibling of the original witness)
  - Context-estimated surnames with a large pool → rarity scales inversely with observed frequency
  - Displayed as `A ≈ B (apellido, rareza X%)` in the match detail panel

**Configuration panel** (collapsed by default):

- Fuzzy threshold slider (50–100, default 80)
- Geographic scale slider in km (default 30 km)
- Per-factor weight sliders (auto-normalised to sum = 1)
- Toggle: include siblings' marriage witnesses in F3
- Toggle: enable the surname-in-witnesses factor (F6)

**Results**:

- Sortable results table with per-candidate probability and individual factor scores
- Visual progress bars coloured green (≥ 70 %), yellow (40–70 %), or red (< 40 %)
- Expandable detail panel per candidate showing which witnesses matched (full or surname), which did not, and for which events
- **Narrative summary in natural language** (ES / EN): a coherent, paragraph-form account of the evidence — typical marriage age and expected birth range, per-candidate analysis with matched witnesses, temporal and geographic coherence, and a conclusion naming the most probable candidate or flagging a tie when two candidates are within 10 percentage points of each other

**🤖 AI Candidate Analysis** *(requires local LLM)*: after the narrative, an expandable panel sends the ranked candidates and the existing rule-based narrative to the AI assistant, which produces an enriched interpretive commentary — explaining which evidence is strongest, contextualising surname patterns, and suggesting which additional record types (baptismal, testamentary, marriage dispensations) would confirm the identity.

---

#### Completion Engine (batch mode)

The batch engine automates the most time-consuming task in pre-modern genealogical research: finding the missing parents of individuals whose marriage records do not name them. It runs a Bayesian analysis over the entire tree, detects every spouse with no known parents, and ranks potential father or mother candidates from within the tree itself.

---

#### How it works

For each marriage in the GRAMPS tree where at least one spouse has no known parents, the engine:

1. Extracts the **witnesses recorded in the marriage act** from the GRAMPS XML — the same witness data used by the Candidate Identification sub-page in the General module
2. Searches the tree for **parent candidates** matching the orphan's surname, expected birth year range (derived from the tree's own marriage-age statistics), and geographic area (≤ 50 km)
3. Scores each candidate using the same **Bayesian likelihood-ratio model** as the manual Candidate Identification page, extended with a genealogical factor specific to this batch mode:

| Factor | Weight | Description |
|--------|--------|-------------|
| F1 — Marriage witnesses vs. candidate's baptism witnesses | 35 % | Overlap between the marriage act witnesses and the witnesses at the candidate's own baptism |
| F2 — Marriage witnesses vs. siblings' baptism witnesses | 20 % | Overlap with the union of witnesses from all of the candidate's siblings' baptisms |
| F3 — Marriage witnesses vs. siblings' marriage witnesses | 15 % | Overlap with witnesses from the candidate's siblings' marriages |
| F4 — Temporal coherence | 15 % | Gaussian score: how close the candidate's birth year is to the expected year (marriage year − typical parent age) |
| F5 — Geographic coherence | 10 % | Exponential decay on Haversine distance between candidate's baptism place and the marriage place |
| F6 — Candidate surname in witnesses | 5 % | Fraction of marriage witnesses who share a surname with the candidate |
| F7 — Generational witness overlap | 15 % | Takes the best of two sub-signals: (a) overlap between the orphan's own baptism witnesses and the candidate's baptism witnesses; (b) overlap between the baptism witnesses of the orphan's *children* and the candidate's baptism witnesses — exploiting the common practice of grandparents acting as godparents of their grandchildren |

Factors with no available data score `None` and do not penalise the candidate — their weight is redistributed proportionally among the active factors. A uniform prior over all candidates is applied after individual scoring.

**Typical parent age** is derived dynamically from the tree, using the same expanding-window algorithm as the manual identification page: it first tries a ±30 year window around the target marriage year, then ±60, then ±120 if the local sample is too small (< 5 individuals per sex).

---

#### Three-tab interface

**Tab 1 — Summary**

Four headline metrics computed over the full batch:
- Total orphaned spouses analysed
- Number with at least one candidate found
- Number of high-confidence cases (top candidate probability ≥ 65 %)
- Number of cases with no baptism witnesses (low-evidence mode)

A warning banner flags the low-evidence count, since without witnesses only F4 and F5 are active.

**Tab 2 — Results**

A scrollable, fully sortable table showing all results that pass the active sidebar filters. Columns include orphan name, marriage ID, year, role sought (father / mother), top candidate name, probability, and an evidence quality indicator.

A **search box** narrows the table instantly by any fragment of the orphan's name, their GRAMPS individual ID, or the marriage family ID. When the filtered set has 50 or fewer entries, a dropdown also appears for direct case selection.

Clicking any row selects the case and navigates to the Detail tab. The full table can be exported to CSV.

**Tab 3 — Detail**

For the selected case, shows:
- The marriage act witnesses, the orphan's own baptism witnesses (if any), and the baptism witnesses of the orphan's children (the F7 signal sources)
- A **natural-language narrative** (ES / EN) explaining the evidence: typical marriage age and expected birth range, per-candidate witness matches, temporal and geographic coherence, and a conclusion naming the most probable parent or flagging a tie
- A candidate table with per-factor scores including F7 (with a breakdown of how many matches came from the orphan's baptism vs. the children's baptisms)
- **Save to confirmed results** / **Remove saved** buttons: confirmed cases are written to `data/family_completion_results.json` and are automatically picked up by the **Export to GRAMPS** module as notes on the relevant marriage families. Re-running the analysis does not overwrite this file — the batch lives only in the session, and only your manually confirmed cases persist on disk
- **❌ Reject this candidate** button: marks the top-scoring candidate as explicitly *incorrect*, even though the model ranked it highest. Unlike a normal "not confirmed" case (which simply isn't saved), a rejection is recorded — with its full per-factor scores — in `data/rejected_candidates.json`. This exists because confirmed cases are, by construction, always the top-ranked candidate (the review flow doesn't let you pick a lower-ranked one), so without explicit rejections there is no negative signal anywhere in the data to eventually learn from. Rejecting is optional and reversible (**↩️ Undo rejection**)

**🤖 AI Explanation** *(requires local LLM)*: at the bottom of each detail view, an expandable panel generates a plain-language explanation of why the top candidate is or is not likely the parent — describing the witness evidence, temporal and geographic fit, and suggesting next steps to confirm the filiation. The LLM configuration is shown directly in the Family Completion sidebar.

---

#### Sidebar filters

- **Minimum probability** slider (10 %–95 %, default 35 %): hides cases where the top candidate falls below the threshold
- **Only with witnesses** checkbox: restricts results to cases where the marriage act has at least one recorded witness
- **Role filter**: show only cases where the missing parent is the father, or only the mother, or both

---

#### Persistent data

| File | Purpose |
|---|---|
| `data/family_completion_results.json` | Manually confirmed parent–child candidate links, consumed by the Export to GRAMPS module |

---

### Investigación — Research Agenda, Archive Search & Research Diary

This module unifies three complementary views for organising ongoing research: a prioritised **task agenda** aggregating findings from every other module, **archive document search** for witnesses of significant social standing, and a **research diary** narrating what has already been decided. It is organised in three tabs: **Agenda de tareas**, **Búsqueda de archivo**, and **Bitácora de investigación**.

---

#### Agenda de tareas — Research Agenda

Aggregates actionable findings from across the app into a single prioritised work queue, so you don't have to visit every module separately to know what to do next:

- **From General**: active (non-dismissed) inconsistencies, and leaf nodes (people with no known parents) whose research feasibility is `possible` given the parish record coverage configured in Extremos del árbol — leaf nodes with `unknown` feasibility (e.g. no record coverage configured yet for their place) are intentionally excluded, since there is nothing actionable to suggest without that data
- **From Family Completion**: unconfirmed parent candidates above a probability threshold
- **From Testigos**: witness identity clusters still pending confirmation, weighted by uncertainty
- **From Identity Resolution**: tree–witness pairs in the "review" probability band

Each task carries a priority (🔴 Critical / 🟡 High / 🟢 Medium), a source module, and a status (`pending` / `in_progress` / `done` / `discarded`) that you can update along with free-text notes and a "source found" field. **Regenerar tareas** re-scans all sources and merges the result with your saved decisions — merging is done by a stable content-based key (not by task ID), so re-running the analysis never resets a status or note you already set, and a task automatically disappears if its underlying finding no longer exists (e.g. the inconsistency was fixed). State persists in `data/research_tasks.json`.

**Filters**: status, source module, priority, and free-text search by person name or task title.

---

#### Bitácora de investigación — Research Diary

Automatically narrates, in plain language, the research decisions already made elsewhere in the app — no separate note-taking required. It reads from the same persisted files other modules already write to and turns them into a readable chronological account:

- **With a recorded date** (most recent first): witness identity confirmations/rejections/tree links (`confirmed_links.json`), and research tasks that have moved out of `pending` status (`research_tasks.json`)
- **Without a recorded date** (listed separately, not interleaved with the dated entries so as not to imply a false chronology): confirmed parent/mother candidates from Family Completion, and high-confidence (`auto_merge`) tree–witness identity links — these sources don't currently record a per-decision timestamp

A free-text search filters entries by the person or witness name involved. The full diary (dated and undated sections) can be exported to a Markdown file for use as a research log or to share progress with another researcher.

> **Note:** this feature only narrates decisions made *after* it was introduced, plus any prior confirmations that already existed in `confirmed_links.json`/`family_completion_results.json`/`identity_resolution_results.json` at the time — earlier ones simply appear without a date rather than being lost or misdated.

---

#### Búsqueda de archivo — Archive Document Search

This tab automates the discovery of historical documents for witnesses of significant social standing. It scans all confirmed witnesses across the loaded GRAMPS file, identifies those whose event notes classify them as high-ranking or professionally notable, and searches national historical archives on their behalf.

---

#### How it works

1. **Candidate detection**: the module reads the witness dataset (shared via session state from the Testigos module) and filters for witnesses whose notes classify as `rango_social` (social rank) or a relevant profession — notaries, surgeons, clergy, merchants, military officers, etc. Only witnesses appearing in at least two events are considered (configurable).
2. **Country detection**: each witness's known places of activity are matched against an index of ~300 historical toponyms covering 9 countries. The module automatically proposes the most likely country of origin. The user can override this at the module level or per witness.
3. **Archive selection**: based on the detected country, the module selects the appropriate national archive(s). If automatic search is feasible (currently only PARES for Spain), it runs the search pipeline. For all other countries, it generates direct links the user can open manually.
4. **LLM query generation** *(requires local LLM)*: the assistant generates 2–3 targeted archive search queries in the appropriate language, using the witness's name, notes, probable dates, and places as context.
5. **Document scraping and evaluation**: for scrapable sources (PARES), the queries are executed (exact-phrase search restricted to the witness's date range) and the returned document titles are sent back to the LLM, which scores each one for relevance (0–10) and provides a brief explanation. If PARES cannot be reached, the search is shown as an **error** — not as "no documents" — and the direct search links are still offered; if only some queries fail, a warning says how many.
6. **Result display**: documents are shown with colour-coded relevance badges (high / medium / low) and a summary of why each one may relate to the witness. Direct search links are always included alongside any automatically retrieved results.
7. **Cache persistence**: completed searches are saved to `data/archive_findings.json` keyed by witness name + note, so they survive page reloads and new sessions. Failed searches are not served from the cache, so they can simply be retried. A "clear cache" button per witness forces a fresh search.

---

#### Supported archives by country

| Country | Archive | Search type |
|---------|---------|------------|
| 🇪🇸 Spain | [PARES](https://pares.cultura.gob.es) (Portal de Archivos Españoles) | Automatic scraping |
| 🇵🇹 Portugal | [Digitarq](https://digitarq.arquivos.pt) · [FamilySearch PT](https://www.familysearch.org) | Direct link only |
| 🇫🇷 France | [Archives nationales](https://www.archives-nationales.culture.gouv.fr) · [FranceArchives](https://francearchives.gouv.fr) | Direct link only |
| 🇩🇪 Germany | [Archivportal-D](https://www.archivportal-d.de) · [Matricula](https://data.matricula-online.eu) | Direct link only |
| 🇮🇹 Italy | [SAN](https://san.beniculturali.it) · [FamilySearch IT](https://www.familysearch.org) | Direct link only |
| 🇬🇧 UK | [The National Archives](https://www.nationalarchives.gov.uk) · [FindMyPast](https://www.findmypast.co.uk) | Direct link only |
| 🇷🇺 Russia | [RGADA](https://rgada.info) · [Ancestry](https://www.ancestry.com) | Direct link only |
| 🇸🇦 Arab world | [QNLHD](https://www.qnl.qa/en/research/heritage) | Direct link only |
| 🇨🇳 East Asia | [CBDB](https://projects.iq.harvard.edu/cbdb) | Direct link only |

Archives marked "Direct link only" require either a login, a JavaScript-heavy SPA interface not amenable to scraping, or a script-specific transcription system. The app shows a clear warning explaining the reason in each case, so the user knows what to expect before clicking.

---

#### Archive search panel in Superpadrinos

An archive search expander is also embedded directly in the **Superpadrinos** (Top Witnesses) profile page. For any top witness whose notes qualify them as important, the expander allows:

- Selecting the country (auto-detected from place names)
- Running a targeted archive search for that individual
- Viewing cached results from a previous search
- Clearing the cache to force a fresh search

This allows the user to investigate a specific witness without navigating to the Investigación module.

---

#### Configuration

The archive search pipeline uses the shared LLM settings from the **🤖 AI assistant (LLM)** sidebar expander (provider, API key, model, timeout). See the [AI Assistant configuration](#configuration-1) section for the full list of settings and per-provider options.

---

#### Persistent data

| File | Purpose |
|------|---------|
| `data/archive_findings.json` | Cached archive search results per witness + note; keyed by `{witness_name}::{note}` |

---

### Export to GRAMPS (Write-back)

This module closes the research loop: it takes all the analytical work done in Rayzes — confirmed witness identities, detected inconsistencies, Family Completion Engine candidates, archive source citations, identity resolution results, and completed research tasks — and writes them back into GRAMPS as standard notes, tags, and source citations.

Two write-back paths are available:

- **Download as .gramps file** — generates an enriched copy of the GRAMPS XML file for local import. Works with both file-upload and Gramps Web API data sources.
- **Sync with Gramps Web API** — writes changes directly to the live server, with no file to manage. Only available when a Gramps Web API connection is active.

---

#### What it writes

**Group 1 — available in both modes**

| Data source | Written as | Target in GRAMPS |
|---|---|---|
| Confirmed witness links (`confirmed_links.json`) | `<note>` on the person | Person record |
| Confirmed witness event notes (`confirmed_links.json`, `note` field) | `<note>` on the event's Witness attribute | Event attribute |
| Active inconsistencies (excluding `dismissed_inconsistencies.json`) | `GenHelper:Error` or `GenHelper:Warning` tag | Person or family record |
| Family Completion Engine candidates (prob ≥ threshold) | `<note>` on the family | Family (marriage) record |

**Group 2 — API sync mode only**

| Data source | Written as | Target in GRAMPS |
|---|---|---|
| Archive document findings (`archive_findings.json`) | `Repository` + `Source` + `Citation` | Person record (citation list) |
| Identity resolution pairs (`identity_resolution_results.json`, prob ≥ threshold) | `<note>` on the person | Person record |
| Completed research tasks (`research_tasks.json`, status=done with source) | `<note>` on the person | Person record |

**Note wording examples:**

> *"Testigo confirmado: [witness name] identificado como [person name] ([GRAMPS ID]) por GenHelper [date]."*

> *"Candidato probable a [father/mother] de [orphan name]: [candidate name] (prob=XX%). Factores: F1=X, F4=X, F5=X. Generado por GenHelper [date]."*

> *"Posible identificación con testigo '[witness name]' (confianza XX%) por GenHelper [date]."*

> *"Tarea completada: [title]. Fuente: [found_source]. [notes] [GenHelper date]"*

**Inconsistency tags** use two fixed tag definitions:
- `GenHelper:Error` (red `#CC0000`) — biological impossibilities
- `GenHelper:Warning` (orange `#FF8C00`) — statistically anomalous but possible

---

#### API sync — write strategy

When syncing to Gramps Web API, two strategies are available (selectable in the **Advanced options** expander):

- **Single transaction (recommended)**: all standard operations are sent in one atomic `POST /api/transactions` call — either everything lands or nothing does. If the server rejects the transaction (e.g. does not support intra-transaction note references), the module automatically falls back to sequential mode.
- **Individual requests (fallback)**: each note creation (`POST /api/notes`) and object update (`PUT /api/{type}/{handle}`) is made separately, with ETag-based conflict detection. Partial failures are reported in the change log rather than rolling back.

Archive citations (Group 2, item #5) always use individual requests internally because they require a multi-step chain: Repository → Source → Citation → Person update.

---

#### Duplicate detection

Before writing any note or tag, the module checks whether the target object already carries an equivalent annotation — both on the live server (for API sync) and from the current session's in-progress writes. Duplicates are silently skipped. The check uses text prefix matching identical to the file-download path.

---

#### Collision-safe ID allocation (file-download mode)

The module scans all existing handles and numeric IDs in the GRAMPS file before creating anything new. Note IDs follow `N{NNNN}`, tag IDs follow `T{NNNN}`, and handles are `_` + `secrets.token_hex(14)` (28-character hex strings checked against all existing handles). No existing data is ever modified or deleted.

---

#### UI

**Export destination selector** (shown when a Gramps Web API connection is active):
- `⬇️ Download as .gramps file` — classic path, always available
- `🌐 Sync with Gramps Web API` — direct server write, requires active connection

**Group 1 checkboxes** (both modes):
- Witness confirmation notes (default: on)
- Inconsistency tags (default: on)
- Family Completion Engine candidate notes (default: on)
- Minimum probability slider for candidates (default: 65 %)

**Group 2 checkboxes** (API mode only, default: off):
- Archive source citations
- Identity resolution notes + confidence threshold slider (default: 75 %)
- Completed research task notes

**Preview metrics**: how many items of each type would be written, computed before any action is taken.

**Tree mismatch warning**: shown if the loaded data diverges significantly from the saved batch results.

**Sync result**: success/partial/error banner with count of operations applied. An expandable **change log** lists every note, tag, and citation written, with the affected person or family ID.

---

#### Technical notes

- File-download path: **lxml** with fallback to `xml.etree.ElementTree`; output is gzip-compressed `.gramps` identical to what GRAMPS produces
- API sync path: `requests` with `Authorization: Bearer {token}`; all writes use `timeout=30 s`; ETags are used for PUT operations
- Both paths share the same deduplication and note-text logic; only the output target differs
- The module works in both file-upload and Gramps Web API data source modes; inconsistency detection adapts automatically to the active source

---

### AI Genealogy Assistant (RAG)

This module provides an AI chat interface over your genealogical data, supporting three LLM provider modes. All data stays local when using the local provider — no cloud services are required in that mode.

---

#### LLM providers

The assistant supports three providers, selectable from the sidebar dropdown:

| Provider | Description |
|---|---|
| **Local** (default) | Any OpenAI-compatible local server: [llama-swap](https://github.com/mostlygeek/llama-swap), Ollama, LM Studio, llama.cpp server, etc. No API key required. Privacy-preserving — no data leaves your machine. |
| **Claude API** | Anthropic's hosted models via the official `anthropic` Python SDK. Requires an [Anthropic API key](https://console.anthropic.com/). Available models: `claude-opus-5-5` (default), `claude-sonnet-5-5`, `claude-haiku-5-5`. If a request is declined by Claude's safety filters, it is retried automatically on a fallback model (Opus and Sonnet). Embeddings are not available via Claude, so the index always uses TF-IDF retrieval in this mode. |
| **OpenAI API** | OpenAI's hosted models. Requires an [OpenAI API key](https://platform.openai.com/). Default model: `gpt-4o` (any model name accepted). Embedding-based retrieval is available when the model supports `/v1/embeddings`. |

API keys are kept only in memory — they are never written to disk or logs. Instead of typing the key in every session, you can set it as an environment variable (`ANTHROPIC_API_KEY` / `OPENAI_API_KEY`) or in `.streamlit/secrets.toml` (git-ignored):

```toml
ANTHROPIC_API_KEY = "sk-ant-..."
```

The provider is configured once, in the **🤖 AI assistant (LLM)** expander of the sidebar, and applies to every module that uses AI features (AI Assistant, Historical Context, Archive Document Search, Candidate Identification, Family Completion). Provider, models, server URL and timeout — never the keys — are saved to `data/llm_settings.json`, so they survive restarts. The **Test connection** button sends a minimal request to check the configuration.

---

#### How it works

1. When you navigate to the **AI Assistant** section, the app automatically indexes your loaded `.gramps` file and any additional documents you upload. Each person, family, and event with notes or witnesses becomes a searchable chunk.
2. When you ask a question, the system retrieves the most relevant chunks (by TF-IDF keyword search, or semantic embedding search if the selected provider and model support `/v1/embeddings`) and sends them as context to the LLM along with your question.
3. The LLM answers using only the provided context and is instructed not to invent data absent from your records.

---

#### Pre-computed tree statistics

In addition to the chunk retrieval, the assistant always injects a **global statistics block** computed at index build time. This enables accurate answers to aggregate questions that no retrieval system could otherwise answer, such as:

- Who is the oldest known ancestor and when were they born?
- What was the average age difference between spouses at marriage in the 18th century?
- What is the average lifespan recorded in the tree, broken down by century?
- What is the estimated infant mortality rate in the dataset?
- What was the average number of children per family? What was the largest family?
- How long on average was the gap between consecutive siblings?
- Which individuals married more than once?
- What percentage of people have no recorded birth year (data completeness)?
- What were the most frequent birth and death places?
- What fraction of people died in a different place from where they were born?

The statistics block is recalculated every time the index is rebuilt and covers: population counts by sex, date ranges, oldest and most recent individuals, top surnames, top birth and death places, lifespan by century, infant mortality, family size distribution, interbirth intervals, remarriage counts, marriage age by sex and century, age difference at marriage by place, and data completeness indicators.

---

#### Uploading additional documents

You can upload `.pdf` and `.txt` documents alongside the `.gramps` file (e.g. transcribed parish records, historical context documents, research notes). All documents are indexed together with the GRAMPS data. The index rebuilds automatically whenever the set of uploaded files changes.

---

#### Configuration

Provider settings live in the shared **🤖 AI assistant (LLM)** sidebar expander; Top-K and Max context tokens are specific to the AI Assistant and appear in its own sidebar. The available fields change depending on the selected provider:

**Local provider:**

| Setting | Default | Description |
|---|---|---|
| LLM server URL | `http://127.0.0.1:9292/v1` | Base URL of any OpenAI-compatible API (llama-swap, Ollama, LM Studio…) |
| Model name | `qwen3-14b` | Model identifier sent in the request |

**Claude API:**

| Setting | Default | Description |
|---|---|---|
| API Key | _(required)_ | Anthropic API key — stored in memory only, never written to disk; can also come from `ANTHROPIC_API_KEY` or `.streamlit/secrets.toml` |
| Model | `claude-opus-5-5` | Select from `claude-opus-5-5`, `claude-sonnet-5-5`, or `claude-haiku-5-5` |

**OpenAI API:**

| Setting | Default | Description |
|---|---|---|
| API Key | _(required)_ | OpenAI API key — stored in memory only, never written to disk; can also come from `OPENAI_API_KEY` or `.streamlit/secrets.toml` |
| Model name | `gpt-4o` | Any OpenAI model name (e.g. `gpt-4o-mini`, `gpt-4-turbo`) |

**Common settings (all providers):**

| Setting | Default | Description |
|---|---|---|
| Top-K | 5 | Number of chunks retrieved per question |
| Max context tokens | 3000 | Total token budget for context + history |
| Response timeout | 300 s | Maximum time to wait for an LLM response before showing an error |

**Top-K** controls how many text fragments are retrieved and sent to the LLM. Higher values give the model more context for broad questions but slow down responses and may introduce irrelevant content for specific ones. 5–8 works well for person/family lookups; 10–15 is better for open-ended questions.

**Max context tokens** is the total token budget for the message sent to the LLM (system prompt + statistics block + retrieved chunks + conversation history). Increase this if the model seems to forget earlier turns in a long conversation. Keep it well below your model's context window limit.

**Response timeout** sets the maximum number of seconds the app will wait for the LLM to respond. The default of 300 s accommodates slow or quantized local models. Raise it for very long narrative generation tasks or lower it for fast inference servers. This setting is shared across the standalone AI Assistant and the embedded AI panels in other modules.

> **Shared configuration**: provider, API key, model and response timeout are set once in the **🤖 AI assistant (LLM)** sidebar expander and apply to every module. The model and key are remembered per provider, so switching between Local and Claude does not lose either configuration.

---

#### Index persistence

The search index is saved to `data/rag_index/` and reused across sessions. It is automatically rebuilt if:
- The `.gramps` file has changed (detected via MD5 hash)
- The set of uploaded documents has changed (detected by filename list)
- You press the **🔄 Rebuild index** button manually

---

#### Requirements

- **Local provider**: a running LLM server with an OpenAI-compatible API (tested with llama-swap + Qwen3-14B / Qwen3-8B GGUF models). No GPU required for TF-IDF retrieval; a GPU is only needed to run the model itself.
- **Claude API**: an [Anthropic API key](https://console.anthropic.com/) and the `anthropic` Python package (included in `requirements.txt`).
- **OpenAI API**: an [OpenAI API key](https://platform.openai.com/). No additional packages required beyond `requests`.
- Python packages installed automatically via `requirements.txt`: `pypdf>=4.0`, `rank-bm25>=0.2.2`, `anthropic>=0.40.0`.

---

### Vincular Imágenes (Ecclesiastical Image Linker)

This module automates linking scanned ecclesiastical images (baptism, marriage, and death certificates from parish archives) to the correct events and individuals in GRAMPS.

It works in two modes, selectable automatically based on the active data source:

- **File mode**: upload a `.gramps` file, run the scan, download a modified `.gramps` file ready to import back into GRAMPS Desktop
- **API mode**: connect to Gramps Web API; images are uploaded directly to the server and linked in place — no file download needed

---

#### Image naming convention

The module expects files named according to a consistent pattern:

```
TIPO_EVENTO NOMBRE_COMPLETO AÑO [parte].ext
```

Examples:
```
BAUTISMO ANTONIO FERRANDIS MORA 1755.jpg
MATRIMONIO ANTONIO BLASCO Y SEBASTIANA NADAL 1585.jpg
DEFUNCION RAFAELA BURLO PORTES 1892.jpg
BAUTISMO FRANCISCO MULA MORENO 1651 1.jpg
```

Supported event types: `BAUTISMO`, `MATRIMONIO`, `DEFUNCION`, `VELACION`, `CONFIRMACION`. If the event type is unrecognised but a name is parseable, the image is associated to the person directly rather than to a specific event.

Marriage images (`MATRIMONIO`) are linked to the family record, not to a person.

---

#### How it works

1. **Scan**: the module scans the selected folder, extracts type + name + year from each filename, and compares names against all people in the tree using a two-stage matching algorithm:
   - **Automatic match** (token similarity ≥ 0.6): image is immediately queued for linking, associated to the most likely event of the correct type and year
   - **Fuzzy suggestion** (combined score ≥ 0.30): up to 3 candidate IDs are shown in an interactive table for manual confirmation
   - **Homonym disambiguation**: when two people share the same name, the year in the filename is used to break the tie by finding whichever person has the relevant event closest to that year

2. **Review**: the results page shows four metric counters (total images / new / already processed / unparseable) plus two tables:
   - **Automatic matches** (read-only): filename, type, name, year, GRAMPS destination
   - **Pending images** (editable): same columns plus three fuzzy suggestions with IDs, names, and similarity scores — the user fills in a `gramps_id_confirmado` column for any image they want to confirm

3. **Apply**: a single button applies all automatic matches plus any manually confirmed ones:
   - **File mode**: generates a modified `.gramps` file with all `<object>` blocks and `<objref>` references inserted. The XML is manipulated as plain text (never re-serialised via ElementTree) to preserve the original `xmlns` attribute, which GRAMPS requires to determine the schema version.
   - **API mode**: uploads each image file to the Gramps Web API (`POST /api/media`) and attaches the returned media handle to the target event, family, or person (`GET` + `PUT` with ETag)

4. **Registry**: every successfully linked image is recorded in `data/media_linker_registro.json`. On subsequent scans of the same folder, already-processed images are skipped automatically — only new arrivals are analysed.

---

#### Persistent data

| File | Purpose |
|---|---|
| `data/media_linker_registro.json` | Registry of already-linked images (filename → GRAMPS ID + destination + date); prevents re-processing in future sessions |

---

#### Standalone script

The same logic is also available as a standalone command-line script (`gramps_link_images.py` in the project root), which operates directly on a `.gramps` file without launching the Streamlit app. Run `python gramps_link_images.py --help` for usage.

---

## AI Integration across modules

The local AI assistant is not limited to its own dedicated section. It is embedded as an **optional, non-intrusive complement** in three other modules. In each case the AI panel appears inside a collapsed expander — if the LLM server is not running, the rest of the page is completely unaffected.

| Module | Where the AI panel appears | What it produces |
|--------|---------------------------|-----------------|
| **General → Historical Context** | Timeline tab, after selecting an individual or family | Contextualised historical narrative weaving personal events with uploaded municipal history documents |
| **Family Completion → Candidate Identification** | After the scoring results and rule-based narrative | Enriched interpretive commentary on the ranked candidates, evidence strengths, and suggested record types to search next |
| **Family Completion → Completion Engine** | Detail tab, at the bottom of each case | Plain-language explanation of the top candidate's probable filiation and recommended next steps |
| **Investigación → Archive Document Search** | Search pipeline for each witness candidate | Generates targeted archive query strings and evaluates returned document titles for relevance, with a 0–10 score and brief explanation per document |

### How the shared index works

All three embedded panels use the same RAG index as the standalone AI Assistant. The index is keyed by the MD5 hash of the loaded `.gramps` file and the sorted list of uploaded document filenames — it is rebuilt only when the source data changes, and reused transparently otherwise.

For the Historical Context panel, you can additionally upload PDF or TXT documents specific to that municipality (e.g. local history books). These are merged with any documents already loaded in the AI Assistant before building the index. Uploading a new historical document triggers a one-time index rebuild; subsequent selections of individuals or families reuse the cached index.

### LLM configuration

All AI settings are configured in a single place — the **🤖 AI assistant (LLM)** expander in the sidebar, visible from every module. A one-line status under the **Status** panel shows the active provider and model. See [LLM providers](#llm-providers) for details.

---

## Getting Started

### Requirements

- Python 3.10+ (3.10 or 3.11 recommended — required by pinned dependencies such as `numpy==1.26.4` and `pandas==2.2.1`)
- pip

### Installation

```bash
git clone https://github.com/funkytrain/Rayzes.git
cd Rayzes
```

Create and activate a virtual environment:

```bash
# macOS / Linux
python -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

> **Note on PDF export:** The `pdfkit` package (used by the Consanguinity report exporter) requires **wkhtmltopdf** to be installed at the OS level. Without it, PDF export will fail but all other features work normally.
> - **Windows:** Download the installer from [wkhtmltopdf.org](https://wkhtmltopdf.org/downloads.html) and add it to your PATH.
> - **macOS:** `brew install wkhtmltopdf`
> - **Linux:** `sudo apt install wkhtmltopdf`

### Running the App

```bash
streamlit run main.py
```

Open your browser at `http://localhost:8501`.

> **Local only by default.** `.streamlit/config.toml` sets `server.address = "localhost"`, so the app is not reachable from other devices on your network. To open it from a tablet or another computer on your LAN, run `streamlit run main.py --server.address 0.0.0.0` (or change that line) — anyone on the same network will then be able to open it.

The top of the sidebar shows a **Status** panel: the active data source (file name and size, or the Gramps Web server and the minutes left in the session), the number of people in the tree, the configured AI provider, and how many warnings are pending.

If part of a page fails while the rest keeps working (for example, one module's research tasks cannot be generated), a **⚠️ Features with problems** expander appears at the bottom of the sidebar describing what failed; the technical details go to the console. Data files that cannot be read are set aside as `<name>.corrupt-<timestamp>` and reported the same way, instead of being silently treated as empty.

On startup you can either:

- **Upload a `.gramps` file** — the standard export format from the [GRAMPS genealogy application](https://gramps-project.org/). Use *Family Trees → Export → GRAMPS XML* inside GRAMPS to generate it.
- **Connect to Gramps Web API** — open the **🌐 Gramps Web API** expander in the sidebar, enter your server URL, username, and password, and click *Connect*. Requires a running [Gramps Web](https://www.grampsweb.org/) instance. See the [Data Sources](#data-sources) section for details.

### Interface and theme

- **Section menu**: the sidebar lists the modules with an icon each (General, Testigos, Consanguinidad, ADN, Migración, Completar Familias, Investigación, Exportar, Asistente IA, Vincular Imágenes). Each section has its own URL (for example `/testigos` or `/export`), so you can bookmark it and a page reload keeps you where you were.
- **Look**: a single light *editorial* theme — warm paper background, dark ink text and a burgundy accent — with Nunito Sans as the font. The fonts are loaded from Google Fonts; offline, the browser falls back to a system sans-serif.
- **Maps** use OpenStreetMap tiles, which need no API key.
- **Long lists are paginated**: the lists in *General → Inconsistencias* show 50 rows per page (previous/next buttons above and below each list), so the page stays responsive on large trees.

For contributors, the visual layer is deliberately small and shared:

| File | What it holds |
|---|---|
| `.streamlit/config.toml` (`[theme]`) | Colours, font, border radius and sidebar colours |
| `modules/shared/theme.py` | The few CSS rules the theme cannot express (metric cards, active menu item, buttons…) and the chart palettes (`SEQUENTIAL`, `DIVERGING`, `QUALITATIVE`). Chart colours keep at least 3:1 contrast against the paper background |
| `modules/shared/ui.py` | Reusable components and `SECTION_ICONS` |

Components in `modules/shared/ui.py`:

```python
from modules.shared.ui import section_header, card, plotly_chart

section_header("Title", "optional subtitle", icon=":material/map:", level=0)  # 0 page, 1 section, 2 sub-section

with card("Reciprocity", icon=":material/swap_horiz:"):   # bordered block with a header
    st.dataframe(df)

plotly_chart(fig)   # st.plotly_chart with readable axis/legend colours on the theme
```

Use these instead of bare `st.title` / `st.header` / `st.subheader` and `st.plotly_chart` so every module keeps the same hierarchy and look.

### Persistent Data

The following files in `data/` are created and updated automatically as you use the app:

| File | Purpose |
|---|---|
| `confirmed_links.json` | Confirmed/rejected witness identity matches, possible-relative confirmations (with optional relationship type), and a `decisions_log` of timestamped decisions that feeds the Research Diary; also feeds confirmation notes in the Export module |
| `note_category_overrides.json` | Manual note category reclassifications |
| `gen_record_dates.json` | User-defined civil/parish record coverage ranges per place |
| `dismissed_inconsistencies.json` | Inconsistencies manually dismissed as false positives; dismissed items are excluded from Export tags |
| `historical/<place>.json` | Historical events uploaded per municipality for the Historical Context sub-page |
| `family_completion_results.json` | Manually confirmed parent–child candidates from the Family Completion Engine; fed into Export candidate notes and the Research Diary |
| `rejected_candidates.json` | Explicitly rejected Family Completion candidates, with their full per-factor scores at the time of rejection — captures negative examples not otherwise present in the data |
| `identity_resolution_results.json` | Scored candidate pairs from the Tree–Witness Identity Resolution page; fed into Export identity resolution notes and the Research Diary |
| `archive_findings.json` | Cached historical archive search results per witness (keyed by name + note); produced by the Investigación module and the Superpadrinos archive panel; fed into Export archive source citations |
| `research_tasks.json` | Research task agenda from the Investigación module; completed tasks with a found source are fed into Export task notes and the Research Diary |
| `rag_index/` | Search index for the AI Assistant (chunks, TF-IDF matrix, optional embeddings, pre-computed statistics); rebuilt automatically when source data changes |
| `media_linker_registro.json` | Registry of images already linked to GRAMPS by the Vincular Imágenes module; skipped on future scans |
| `llm_settings.json` | Shared AI settings (provider, models, server URL, timeout) — API keys are never stored |
| `backups/` | Automatic safety copies taken before each restore (`pre_restore_*.zip`, last 10 kept) |
| `tmp/` | Temporary copies of the loaded tree used by the Testigos module (last 5 kept); safe to delete |

These files persist between sessions. Every write is atomic (written to a temporary file and then swapped in), so a crash or a closed window cannot leave a half-written file behind.

### Backup and restore

A **💾 Backup** expander is always available in the sidebar, regardless of which module is active. It exports and imports all your user data in a single ZIP file — useful before risky changes, when migrating to a new machine or when reinstalling the app.

**Export**: click **📦 Prepare backup**, then **⬇️ Download backup** to save `rayzes_backup_<date>-<time>.zip`. The archive contains **every `.json` file under `data/`** — confirmations, rejections, research tasks, archive findings, record coverage ranges, historical context per municipality, AI settings, etc. — plus a small manifest. New data files are included automatically, with no list to maintain.

Excluded: the RAG index (`data/rag_index/`, regenerated automatically), `data/backups/`, `data/tmp/`, quarantined `.corrupt-*` files and your `.gramps` tree itself (keep your GRAMPS database backed up with GRAMPS).

**Restore**: upload a previously exported ZIP in the same expander and click **✅ Restore backup**. Before overwriting anything, the current state is saved to `data/backups/pre_restore_<date>.zip` (the last 10 are kept), so a restore can always be undone by restoring that file. Only `.json` files with safe paths inside `data/` are extracted; anything else in the ZIP is ignored and listed in the report shown after the restore.

### Development

Lint checks use [Ruff](https://docs.astral.sh/ruff/) (configuration in `ruff.toml`; it catches undefined names and syntax errors). To run them automatically on every commit:

```bash
pip install -r requirements-dev.txt
pre-commit install
```

Run them manually with `ruff check .` or `pre-commit run --all-files`.

---

## Data Format

Rayzes supports two data input methods:

### GRAMPS XML file (`.gramps`)

The native export format of [GRAMPS](https://gramps-project.org/), a free and open-source genealogy program.

To export from GRAMPS:

1. Open your database in GRAMPS
2. Go to **Family Trees → Export**
3. Choose **GRAMPS XML** as the format
4. Save the `.gramps` file and upload it to Rayzes

### Gramps Web API

If you run [Gramps Web](https://www.grampsweb.org/), Rayzes connects directly to its REST API (JWT authentication, paginated endpoints). No file export needed. See the [Gramps Web API](#gramps-web-api) section above for setup instructions.

---

Both sources produce an identical internal data model. The app expects people, families, events, and places to be present. Witness references in events (roles: witness, godfather, godmother) are the primary data source for the Testigos module.

---

## Tech Stack

| Layer | Libraries |
|---|---|
| Web UI | Streamlit (custom theme and shared components in `modules/shared/`) |
| Data processing | pandas, numpy |
| XML parsing | lxml |
| Graph analysis | networkx, pyvis |
| Geographic maps | folium, streamlit-folium |
| Fuzzy matching | rapidfuzz, jellyfish |
| Clustering | scikit-learn |
| Visualization | plotly, matplotlib, seaborn |
| Scientific computing | scipy |
| Report templating | Jinja2, pdfkit |
| AI / RAG | scikit-learn (TF-IDF), pypdf, rank-bm25, requests, anthropic |
| Gramps Web API client | requests (JWT auth, paginated REST) |

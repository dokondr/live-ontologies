# Live Ontologies

**An experimental framework for giving an LLM Wiki an explicit, evolving semantic layer.**

Dmitrii Kondratev
dokondr@gmail.com

* **Live Ontologies Repository:**
https://github.com/dokondr/live-ontologies 

* **GitHub Discussions:**
https://github.com/dokondr/live-ontologies/discussions/

* **Presocratics Wiki with Live Ontologies:**
https://dokondr.github.io/live-ontologies-wiki/ 

* **Live Ontologies paper:**
http://dokondr.github.io/papers/live-ontologies.pdf

## Overview

Large language models (LLMs) can compile raw documents into readable, interlinked Markdown wikis, yet a prose-only knowledge base leaves its semantic structure implicit. **Live Ontologies** adds an inspectable, evolving ontology layer on top of an LLM Wiki:

1. **Cumulative Schema Evolution (`Schema`):** Bootstraps an initial ontology schema from a seed text and incrementally extends entity classes, hierarchies, and typed relation signatures as new source texts arrive—preserving element-level `source_document` lineage across updates.
2. **Schema-Guided Instance Extraction (`Ontology`):** Extracts typed nodes, directed relations, descriptions, and evidence passages constrained by a target schema.
3. **Explicit Entity Alignment:** Distinguishes true *identity merges* (`same_entity`) from *related-but-distinct* concepts (`distinct` pairs, such as `Water as arche` vs. `Water` or `Atomism` vs. `Atom`) before modifying the graph.
4. **Deterministic Consolidation & Validation (`ontology_validation.py`):** Reconstructs canonical nodes and edges from verified inputs, preserves source-attributed descriptions and provenance separately from LLM summaries, rejects unsupported LLM-proposed edges, and validates graph integrity against the schema.
5. **Markdown Wiki & Static Site Export (`Graph&Wiki.ipynb`):** Generates interlinked entity pages with forward relations and reverse backlinks for browsing in Obsidian or publishing on the web ([Live Presocratics Wiki](https://dokondr.github.io/live-ontologies-wiki/)).

I created Presocratics Wiki with Live Ontologies to test the idea of LLM evolving ontologies with new texts.


---

## Architecture Pipeline

```text
[1] Seed Text ──▶ Schema.from_text() ──▶ schema_1 (4 classes, 7 relations)
                          │
[2] IEP & SEP Texts ────┴─▶ Schema.update() ──▶ schema_2 ──▶ schema_3 (20 classes, 15 relations)
                                                                 │
[3] Shared Wiki Text ──┬─▶ Ontology.create_ontology_instance(schema_1) ──▶ Instance A (28 nodes, 23 edges)
                       └─▶ Ontology.create_ontology_instance(schema_3) ──▶ Instance B (31 nodes, 29 edges)
                                                                                 │
[4] Instance A + B + schema_3 ──▶ Ontology.align_entities() ───────────────────┴─▶ Alignment Artifact
                                                                                         │
[5] Instance A + B + Alignment ──▶ Ontology.consolidate_ontology() ─────────────────────┴─▶ LLM Proposal
                                                                                                 │
[6] Deterministic Python Repair & Validation ──▶ consolidated_ontology.json (40 nodes, 43 edges)
                                                                                                 │
[7] Graph&Wiki.ipynb ──▶ Markdown Wiki Vault (Obsidian / Static Web)
```

---

## Repository Structure

```text
live-ontologies/
├── pyproject.toml                  # Package configuration (Python >= 3.10)
├── src/live_ontologies/
│   ├── schema.py                   # Schema creation, cumulative updates, and metadata tracking
│   ├── schema_prompts.py           # Prompt templates for schema generation and updates
│   ├── ontology.py                 # Instance extraction, entity alignment, and consolidation
│   ├── ontology_prompts.py         # Prompt templates for extraction, alignment, and consolidation
│   ├── ontology_validation.py      # Deterministic consolidation repair and structural validator
│   ├── llm.py / polza.py / ollama.py # LLM client adapters
│   └── util.py                     # DataFrame comparison and helper utilities
├── create/                         # Jupyter notebooks for running each experimental stage
│   ├── SchemaBuilder.ipynb         # Builds schema_1 -> schema_2 -> schema_3
│   ├── OntologyBuilder.ipynb       # Extracts Instance A and Instance B
│   ├── EntityAlignment.ipynb       # Runs entity alignment across instances
│   ├── OntologyConsolidation.ipynb # Runs consolidation and deterministic repair/validation)
│   └── Graph&Wiki.ipynb            # Generates Markdown wiki files from consolidated_ontology.json
├── text/                           # Source texts (Brief, IEP, SEP, Wikipedia)
├── schema/                         # Generated schema JSON artifacts (schema_1..3.json)
├── ontology/                       # Extracted instances, alignment, and consolidated graph JSONs
├── analyze/                        # Exported CSV tables for schema and ontology analysis
└── wiki/                           # Generated Markdown files
```

---

## Quickstart

### 1. Installation

Requires **Python 3.10+**. Clone the repository, install the required dependencies, and install the package in editable mode:

```bash
git clone https://github.com/dokondr/live-ontologies.git
cd live-ontologies
pip install pandas
pip install openai
pip install -e .
```

### 2. Configure an LLM Adapter

The experiment notebooks use `PolzaLLM` (or `Ollama` for local models) via an OpenAI-compatible API endpoint. Set your API credentials in your environment before running the notebooks:

```bash
export POLZA_API_KEY="your-api-key"
```

### 3. Run the Experimental Workflow

Execute the notebooks in `create/` in sequence—or inspect the pre-generated JSON artifacts in `schema/` and `ontology/`:

1. `create/SchemaBuilder.ipynb` — Creates `schema_1.json` from `text/Presocratics-In-Brief.txt` and evolves it to `schema_3.json` through `Presocratics-IEP.txt` and `Presocratic-Philosophy-SEP.txt`.
2. `create/OntologyBuilder.ipynb` — Extracts `ontology_a.json` (under `schema_1`) and `ontology_b.json` (under `schema_3`) from `text/Pre-Socratic-Philosophy-Wikipedia.txt`.
3. `create/EntityAlignment.ipynb` — Generates `ontology/entity_alignment.json` distinguishing `same_entity` groups from `distinct` pairs.
4. `create/OntologyConsolidation.ipynb` — Produces `ontology/consolidated_ontology.json` and runs deterministic structural checks.
5. `create/Graph&Wiki.ipynb` — Generates one Markdown note per canonical node inside `wiki/` (see the published output at [https://dokondr.github.io/live-ontologies-wiki/](https://dokondr.github.io/live-ontologies-wiki/)).

---

## Presocratic Philosophy Study Results

* **Schema Growth:** `4 classes / 7 relations` (`schema_1`) → `12 classes / 9 relations` (`schema_2`) → `20 classes / 15 relations` (`schema_3`).
* **Instance Extraction (Shared Wikipedia Source):**
  * **Ontology A (`schema_1`):** 28 nodes, 23 relations.
  * **Ontology B (`schema_3`):** 31 nodes, 29 relations.
* **Alignment & Consolidation:** 19 `same_entity` groups merged, 10 `distinct` conceptual pairs preserved, 9 duplicate edges merged, and 4 unsupported LLM-proposed edges rejected—producing a structurally validated graph of **40 nodes and 43 relations**.

---

## Known Limitations & Roadmap

This repository is an exploratory research prototype. Key engineering limitations documented in the working paper include:

* **Independent Alignment Validation:** `align_entities()` currently relies on the LLM's self-reported `validation` object rather than an independent Python check against `(ontology, type, name)` tuples.
* **Relation Drift Protection:** Cumulative updates can introduce subtle label changes (e.g., `argues` becoming `args` in `schema_3`) without explicit migration checks.
* **Passage-Level Citations & CAS Retrieval:** Current evidence fields store ontology stage labels rather than document offsets, and Candidate Answer Subgraph (CAS) query retrieval is part of the target roadmap.

---

## Feedback & Discussion

Have thoughts on the architecture, ontology evolution, or the Presocratics demo? 

**Join the conversation in GitHub Discussions:**

https://github.com/dokondr/live-ontologies/discussions/

or open an issue for bugs and technical questions.

---

## Citation

If you use this code or build on the Live Ontologies architecture, please cite:

```bibtex
@misc{kondratyev2026liveontologies,
  author       = {Dmitrii Kondratyev},
  title        = {Live Ontologies: Giving an LLM Wiki an Evolving Semantic Layer},
  year         = {2026},
  howpublished = {Working Paper},
  url          = {http://dokondr.github.io/papers/live-ontologies.pdf}
}
```


---

## License

* **Code (`src/`, `create/`):** Released under the [MIT License](LICENSE).
* **Paper & Original Documentation:** Licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org).
* **Sample Source Texts (`text/`):** Third-party texts included for experimental reproducibility (such as excerpts from Wikipedia, the *Internet Encyclopedia of Philosophy*, and the *Stanford Encyclopedia of Philosophy*) remain subject to the copyright and licensing terms of their respective authors and publishers.





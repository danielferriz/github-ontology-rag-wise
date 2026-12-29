# Ontology-Guided Knowledge Extraction and Knowledge Graph Construction for Construction Defect Management

Research artifact accompanying the manuscript **Ontology-Guided Knowledge Extraction and Knowledge Graph Construction from Unstructured Construction Reports for Intelligent Defect Management**.

This implementation investigates how large language models (LLMs) and domain ontologies can support the construction of a knowledge graph (KG) from historical construction activity reports and post-construction damage records. The resulting Neo4j property graph supports exploratory retrieval of potentially relevant construction activities, work packages, contractors, building elements, and reported damages.

The implementation is an **ontology-grounded KG approach**, not an automated question-answering or end-to-end GraphRAG system. Cypher queries for the reported evaluation were manually formulated. Retrieved associations do not demonstrate causality or establish contractor responsibility.

> **Reproducibility status:** This documentation describes the current repository snapshot and the experimental configuration in the manuscript. The anonymized workbooks differ from some reported source-record counts, and the snapshot has the compatibility issues documented under [Before running](#before-running). A clean end-to-end rerun is required before claiming that it reproduces the manuscript's numerical results exactly.

## Contents

- [Methodology](#methodology)
- [Repository structure](#repository-structure)
- [Data and ontologies](#data-and-ontologies)
- [Experimental environment](#experimental-environment)
- [Before running](#before-running)
- [Reproducing the workflow](#reproducing-the-workflow)
- [Knowledge graph schema](#knowledge-graph-schema)
- [Evaluation and Cypher queries](#evaluation-and-cypher-queries)
- [Reference results](#reference-results)
- [Troubleshooting](#troubleshooting)
- [Limitations and scope](#limitations-and-scope)
- [Data availability and licensing](#data-availability-and-licensing)

## Methodology

The workflow corresponds to the methodological stages described in the manuscript:

```mermaid
flowchart TD
    A[Construction reports: preprocessed event log] --> C[Project-name coupling and activity time heuristics]
    B[Post-construction damage spreadsheet] --> C
    C --> D[Ontology-guided entity extraction]
    O[Five domain ontologies and ontology summaries] --> D
    D --> E[Contextual binary ontology class assignment]
    O --> E
    E --> F[Neo4j knowledge graph construction]
    C --> F
    F --> G[Manually formulated Cypher queries]
    G --> H[Exploratory retrieval and feasibility assessment]
```

1. **Input preparation and coupling.** The pipeline reads a previously generated construction event log and a damage spreadsheet. Project identifiers associate both sources at the project level. Consecutive reported activity occurrences are consolidated into activity streaks from which start dates, last dates and estimated durations are derived.
2. **Ontology-guided entity extraction.** For each record and ontology, Qwen3 receives the French description and an ontology summary. The model is instructed to return the relevant textual spans in a structured `entities` array without assigning classes.
3. **Contextual class assignment.** Each extracted entity is assessed separately against the declared OWL/RDFS classes of the corresponding ontology. The model receives the original description, a candidate class definition, and record-specific instructions. A positive response permits the entity and its assigned class identifier to be stored in the KG. Entities with no positive assignments are not added as semantic nodes.
4. **Graph construction.** Python uses the Neo4j driver and Cypher `MERGE` operations to construct nodes and relationships, combining source metadata and ontology-derived annotations.
5. **Graph querying.** Researchers manually formulate and execute Cypher queries to investigate selected information needs. No LLM-generated query or answer is required for the reported evaluation.

The original PDF-to-event-log extraction is outside the scope of the graph-construction entry point. The provided spreadsheet is the starting point for reproducing this implementation.

## Repository structure

The following tree focuses on the relevant source files and excludes temporary files, local logs, and generated database storage.

```text
.
├── README.md
├── docker-compose.yml            # Neo4j, Python and PostgreSQL services
├── Dockerfile_python             # Python 3.10 container and dependencies
├── Dockerfile_neo4j              # Legacy/custom build; not used by current Compose
├── apoc-5.26.0-core.jar          # APOC archive; not copied by active Dockerfile
├── code/
│   ├── main.py                   # Main graph-construction entry point
│   ├── setup.py                  # Data preparation and KG population
│   ├── config.yaml               # Runtime configuration
│   ├── requirements.txt          # Python dependencies
│   ├── ontology_entity_identifier.py
│   ├── ontology_entity_assigner.py
│   ├── ttl_reader.py             # Turtle parsing and class information
│   ├── prompt_reader.py          # Prompt loading from XLSX
│   ├── ollama_handler.py         # Structured LLM calls and history logging
│   ├── neo4j_interface.py        # Neo4j database operations
│   ├── postgresql_interface.py   # PostgreSQL connection and call history
│   ├── base_logger.py            # Configuration and file logging
│   ├── tools.py                  # Data and file utilities
│   ├── bert_manager.py           # Additional embedding experiments
│   ├── question_solver.py        # Additional experimental retrieval utilities
│   ├── ollama_client.py          # Standalone Ollama connectivity example
│   ├── dummy.py                  # Development experiments
│   ├── simpleTest.py             # Neo4j development test
│   ├── prompts.xlsx              # Two experimental system prompts
│   ├── ontologies_summary.xlsx   # Ontology descriptions and supplementary notes
│   ├── ontologies/
│   │   ├── bot.ttl
│   │   ├── bpo_fr.ttl
│   │   ├── dot_fr.ttl
│   │   ├── fro.ttl
│   │   └── wdo.ttl
│   └── unstructured/
│       ├── pdf/                  # Optional; original industrial PDFs not distributed
│       └── xlsx/
│           ├── Anonymized_Reports.xlsx
│           └── Anonymized_Sinistres.xlsx
└── postgresql/
    └── scripts/
        └── init-vector.sql        # Initializes the pgvector extension
```

Despite its name, `setup.py` contains application workflow functions; it is not a Python package installer. The graph pipeline is launched with `main.py`.

## Data and ontologies

### Construction activity records

[`code/unstructured/xlsx/Anonymized_Reports.xlsx`](code/unstructured/xlsx/Anonymized_Reports.xlsx) contains worksheets derived from the previously processed construction reports. The graph workflow requires all three sheet names; only `Taches` and `Responsable` are used for graph population.

| Worksheet | Rows in distributed workbook | Relevant columns |
| --- | ---: | --- |
| `Taches` | 3,208 | `Compte rendu`, `Project Name`, `LOT`, `Tâches` |
| `Responsable` | 2,113 | `Project Name`, `LOT`, `ENTREPRISE` (contact fields omitted in anonymized release) |
| `Remarques` | 16,271 | `Compte rendu`, `Project Name`, `LOT`, `REMARQUES` (not ingested by the main KG workflow) |

`Compte rendu` is the report date. The time heuristic derives activity streaks per project, lot and task description, rather than relying on the workbook's nominal `Début` and `Fin` fields.

### Damage records

[`code/unstructured/xlsx/Anonymized_Sinistres.xlsx`](code/unstructured/xlsx/Anonymized_Sinistres.xlsx) contains 559 spreadsheet rows, including three without a damage description, and 490 distinct non-null damage descriptions.

| Column | Meaning |
| --- | --- |
| `Chantier` | Construction project identifier |
| `Sinistre` | French-language damage description |
| `Date` | Date on which the damage was reported |

The source data is in French, while the two LLM system prompts are written in English. Project aliases in the released workbooks must be normalized consistently before matching the construction and damage records.

**Dataset version note:** The manuscript reports 181 construction PDFs, 2,424 task entries and 490 damage records. Direct inspection of the currently distributed workbooks yields the raw row counts above and 173 distinct task descriptions. These are different units of analysis; the exact selection and preprocessing that reconciles the workbook rows with the reported corpus counts must be documented and verified. Do not equate spreadsheet rows with unique graph nodes.

### Domain ontologies

The ontology files are stored in [`code/ontologies/`](code/ontologies/). The manuscript reports the following candidate-class inventory, which includes anonymous class expressions and incompletely annotated classes.

| Ontology | Version reported | Scope | File | Candidate entries |
| --- | --- | --- | --- | ---: |
| Building Topology Ontology (BOT) | 0.3.2 | Spatial organization and building topology | `bot.ttl` | 8 |
| Building Product Ontology (BPO) | 1.2 | Construction products and composition | `bpo_fr.ttl` | 18 |
| Damage Topology Ontology (DOT) | 0.8 | Damages and affected components or areas | `dot_fr.ttl` | 14 |
| Flat Roof Ontology (FRO) | Not specified | Flat roof elements and properties | `fro.ttl` | 8 |
| Water Damage Ontology (WDO) | Not specified | Water-related damages | `wdo.ttl` | 14 |
| **Total** | | | | **62** |

The Turtle reader prioritizes French `rdfs:label` and `rdfs:comment` annotations, with a fallback to available annotations. Ontology imports are not recursively expanded. Ontology summaries and contextual notes are provided in [`code/ontologies_summary.xlsx`](code/ontologies_summary.xlsx); the `Ontology`, `Description`, and `Note` columns associate summaries with ontology filenames.

The exact system prompts are provided in [`code/prompts.xlsx`](code/prompts.xlsx), using these prompt identifiers:

- `ontology_indentify`: ontology-guided extraction (the spelling is intentional in the implementation).
- `ontology_class_assign`: contextual binary class assignment.

## Experimental environment

| Component | Configuration |
| --- | --- |
| Hardware reported in manuscript | Apple M4 Max, 36 GB unified memory |
| Language model | Qwen3, Ollama tag `qwen3:8b` |
| Model configuration reported | 8.2B parameters, Q4_K_M quantization; thinking mode enabled |
| Inference | Ollama on the host machine; API accessed from Python |
| Application runtime | Python 3.10 (Docker) |
| Graph database | Neo4j Community Edition 5.26.0 (Docker) |
| Graph driver | `neo4j==6.0.3` |
| Ollama client | `ollama==0.6.1` |
| RDF processing | `rdflib==7.5.0` |
| Input processing | `pandas==2.3.3`, `openpyxl==3.1.5` |
| Auxiliary database | PostgreSQL 18 with pgvector (`pgvector/pgvector:pg18-trixie`) |

Install Docker with Docker Compose v2 and Ollama on the host. A machine capable of running the specified local LLM is required; the reported hardware is a reference setup, not an independently established minimum requirement.

The application explicitly enables `think=True` and passes a Pydantic JSON schema to Ollama. It does not explicitly override temperature, top-k, top-p, repetition penalty or context size. Record the Ollama version, the downloaded model digest and the effective settings for any replication; a model tag alone does not guarantee bit-for-bit reproducibility. The manuscript reports model-default values of temperature 0.6, top-k 20, top-p 0.95 and repetition penalty 1.0.

## Before running

> **Important:** Run only against a fresh, dedicated experimental Neo4j instance. The current `main.py` calls `init(..., should_drop_neo4j_db=True)` and therefore deletes all existing nodes and relationships in the configured graph before populating it.

The following compatibility issues should be addressed on the anonymized release before executing the full experiment. They are identified from source inspection, not from a completed runtime test.

1. **Removed contact columns.** `set_lot_node()` in `code/setup.py` assumes the `Responsable` sheet contains `RESPONSABLE`, `TEL` and `MAIL`. The anonymized workbook omits them. Adapt the function to omit contact-property writes (preferred), or make these fields optional by reading missing values as empty strings. Do not restore original contact details.
2. **Call-history table.** The main program connects to PostgreSQL and attempts to record structured LLM calls, although vector initialization and vector population are disabled. The initialization SQL currently creates only the vector extension, not the `Calls` table. Create the table as described below, or initialize the history table separately for a clean installation.
3. **Classification output contract.** The class-assignment spreadsheet prompt requests nested `result.Response`/`result.Reason` fields, whereas the Pydantic schema in `ontology_entity_assigner.py` expects top-level `response` and `reason`. Align the spreadsheet prompt and structured schema with the actual experimental contract and test a small example. If the prompt is changed, record the change and rerun the affected experiments.
4. **Consistent entity lookup.** `try_assign_multiple_classes()` retrieves existing annotations using the original entity string but writes the node with its lowercased name. To reliably retain multiple assignments, use the same normalized name for lookup and write. Treat this as a methodological implementation change and re-evaluate the reported counts if it is applied.

These items must not be interpreted as already implemented fixes. Keep the release and manuscript consistent and identify any changes made relative to the original experiment.

## Reproducing the workflow

Execute the following from the root of a local copy of the anonymized repository after reviewing the compatibility notes above.

### 1. Start Ollama and obtain the model

On the host machine:

```bash
ollama pull qwen3:8b
ollama list
ollama show qwen3:8b
```

Ensure the Ollama application or server is running. If it is not already running, start it with `ollama serve` in a separate terminal. The configured host endpoint must be reachable from the Python container. Use a trusted local network/interface only; do not expose an unauthenticated Ollama server to the public internet.

### 2. Review configuration

The active configuration is [`code/config.yaml`](code/config.yaml). The settings below refer to paths and hostnames **inside the Python container**.

| Key | Expected value or purpose |
| --- | --- |
| `ollama_host` | `http://host.docker.internal:11434` for host Ollama on Docker Desktop |
| `ollama_model` | `qwen3:8b` |
| `neo4j_uri` | `neo4j://neo4j` |
| `neo4j_user`, `neo4j_pass` | Match the Neo4j authentication in Compose |
| `db_host`, `db_port` | `db`, `5432` |
| `db_name`, `db_user`, `db_password` | Match the PostgreSQL settings in Compose |
| `ttl_ontologies_dir` | `/code/ontologies` |
| `ontologies_summary_xlsx` | `/code/ontologies_summary.xlsx` |
| `prompt_xlsx` | `prompts.xlsx` (resolved relative to `/code`) |
| `unstructured_xlsx_file` | `/code/unstructured/xlsx/Anonymized_Reports.xlsx` |
| `unstructured_xlsx_file_sinistres` | `/code/unstructured/xlsx/Anonymized_Sinistres.xlsx` |
| `logging_level`, `log_file` | `INFO`, `databuilder` by default |

The repository contains development credentials. Use only a local, isolated environment, replace default credentials consistently if necessary, and never commit real passwords. For a reviewer release, bind the published database ports to loopback (for example `127.0.0.1:8020:7474` and `127.0.0.1:8021:7687`) unless external access is intentionally required.

On Linux, if `host.docker.internal` does not resolve, a possible configuration is to add an `extra_hosts` entry mapping it to `host-gateway` under the `python310` service, and arrange secure host connectivity. The commented Ollama container in Compose is an alternative development configuration, not the experimental M4 host setup.

### 3. Build and start the services

```bash
docker compose up -d --build
docker compose ps
```

The active service names and published ports are:

| Service | Purpose | Host access |
| --- | --- | --- |
| `neo4j` | Stores the property graph | Neo4j Browser: `http://localhost:8020`; Bolt: `bolt://localhost:8021` |
| `python310` | Runs the Python implementation | Use Docker Compose `exec` |
| `db` | PostgreSQL/pgvector and LLM call history | `localhost:8030` |

Python starts an idle `tail` process; starting Compose alone does **not** build the KG. The active Compose file uses the official Neo4j image, not `Dockerfile_neo4j`, and contains configuration for APOC and n10s plugins. The custom Neo4j Dockerfile refers to a local initialization directory not distributed with this snapshot; it is not needed for this execution path.

Check that the databases are ready before launching Python. For example:

```bash
docker compose logs --tail=50 neo4j db
docker compose exec db pg_isready -U postgres
```

Verify the Ollama endpoint from the Python container:

```bash
docker compose exec python310 python -c "from ollama import Client; from base_logger import config; print(Client(host=config.ollama_host).list())"
```

### 4. Initialize the LLM call-history table

For the current snapshot, create the missing `Calls` table without enabling the optional vector workflow. This command uses the default local PostgreSQL role and database; adjust if you change the configuration.

```bash
docker compose exec -T db psql -U postgres -d postgres <<'SQL'
CREATE TABLE IF NOT EXISTS Calls (
    call_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_prompt TEXT,
    user_prompt TEXT,
    model VARCHAR(100),
    response TEXT,
    reasoning TEXT
);
SQL
```

The table stores prompts, responses and model reasoning returned by Ollama. These fields may contain source-data information and must not be published without a separate privacy review. It is not necessary to initialize or populate vector tables to construct the KG.

### 5. Construct the knowledge graph

After making the compatibility adjustments and confirming that the graph database is dedicated to this experiment:

```bash
docker compose exec python310 python main.py
```

The script loads the configuration, connects to Ollama and PostgreSQL, clears the configured Neo4j graph, prepares the reports and damage records, and iterates through the ontology files to perform entity extraction and class assignment.

Execution requires numerous LLM calls: one extraction call per processed record/ontology combination, followed by individual class assessments for extracted entities. Runtime depends on hardware, input size, model response lengths, and the number of candidate entities and classes.

The application writes a local log to `code/databuilder.log`. File logging and progress bars provide information about processing; a normal process exit is not sufficient proof that all decorated operations succeeded. Check logs for errors and run the validation queries below.

### 6. Inspect the graph

Open Neo4j Browser at `http://localhost:8020`, authenticate using the local Neo4j configuration, and execute:

```cypher
MATCH (n)
RETURN labels(n) AS nodeLabels, count(n) AS nodeCount
ORDER BY nodeCount DESC;
```

```cypher
MATCH ()-[r]->()
RETURN type(r) AS relationshipType, count(r) AS relationshipCount
ORDER BY relationshipCount DESC;
```

```cypher
MATCH (e:Element)
RETURN count(e) AS semanticNodes,
       sum(size(coalesce(e.ontclasses, []))) AS storedClassAssignments;
```

Check the projects and work packages against the anonymized input before selecting query parameters:

```cypher
MATCH (c:Chantier)
RETURN c.name AS project ORDER BY project;
```

```cypher
MATCH (l:Lot)
RETURN l.name AS workPackage ORDER BY workPackage;
```

### 7. Stop the environment

```bash
docker compose down
```

The database directories mounted from the host remain available after the containers stop. Back up or isolate these directories before another run that resets Neo4j. Do not include generated storage, logs, or call histories in the distributed repository.

## Knowledge graph schema

```mermaid
flowchart LR
    C[Chantier] -->|HAS_LOT| L[Lot]
    L -->|HAS_RESPONSABLE| R[Responsable]
    L -->|HAS_TASK| T[Task]
    C -->|HAS_SINISTRE| S[Sinistre]
    T -->|HAS_ELEMENT| E[Element]
    S -->|HAS_ELEMENT| E
```

| Node label | Meaning | Merge key | Other properties |
| --- | --- | --- | --- |
| `Chantier` | Construction project/site | `name` | — |
| `Lot` | Work package | `name` | — |
| `Responsable` | Responsible company/subcontractor | `entreprise` | Contact properties exist in original implementation; not needed in anonymized release |
| `Task` | Construction activity | `desc` | `start_date`, `last_date`, `duration` (days) |
| `Sinistre` | Reported damage | `desc` | `date` |
| `Element` | Extracted textual entity | `name` (lowercase) | `ontclasses` |

The `ontclasses` array holds positively assigned ontology identifiers. Named classes are represented by their complete IRIs; the current reader can also admit non-IRI identifiers for anonymous class expressions. The graph is a Neo4j property graph, not an OWL reasoning or consistency-checking system.

Shared entity names permit graph traversal between construction activities and reported damage. Identical task descriptions, damage descriptions or lot names may also be merged across contexts. As a result, shared nodes do not necessarily represent identical real-world instances and properties can be overwritten on reused nodes.

## Evaluation and Cypher queries

The feasibility assessment considers 38 questions elicited from engineering research collaborators. Ten were retained for investigation (26.3% coverage). This percentage measures the scope of the information needs selected for retrieval, not query accuracy, classification accuracy or defect-prediction performance.

The ten implemented queries are reproduced in the appendix below. Project names have been parameterized and a stray LaTeX command removed for anonymous use. The original query logic is retained apart from adapting the A2 company-name exclusion into a parameter. Set parameters according to the actual anonymization mapping to reproduce the original selection. These adaptations have not been executed against a rebuilt graph.

| ID | Retrieval objective | Interpretation boundary |
| --- | --- | --- |
| A2 | Work packages associated with reported complications | No causal attribution or verified evidence of subcontracting frequency |
| A6 | Contractor-linked damage associations | Not proof of responsibility or exclusive waterproofing-related damages |
| B1 | Frequency of ontology-tagged damage-related entities | Sensitive to the quality of extraction and classification |
| B2 | Damage-related terms grouped by work package | Restricted to represented information; building type is not modeled explicitly |
| B3 | Building components associated with repeated damages | Shared terms do not identify the same physical instance |
| B4 | Damage descriptions and reporting dates for one project | Reporting date does not imply onset date |
| B6 | Spatial mentions in reported damage descriptions | Does not establish environmental hazard exposure |
| C2 | Shared-entity counts by company and work package | Counts linking terms, not proven defects attributable to the company |
| E1 | Damage descriptions and reporting dates for one project | The implemented query lists records; it does not explicitly calculate types, locations or a count |
| E2 | Frequency of location-related annotations | Limited to extracted textual location mentions |

The current repository does not include the full list of 38 questions as a separate file. That list and its selection decisions should be supplied as an evaluation artifact before claiming that the complete assessment is independently reproducible.

## Reference results

These are **the results reported in the manuscript for the original experimental graph**, not guaranteed outputs of a new anonymized run.

| Node label | Reference count | Relationship type | Reference count |
| --- | ---: | --- | ---: |
| `Chantier` | 3 | `HAS_LOT` | 52 |
| `Lot` | 56 | `HAS_RESPONSABLE` | 58 |
| `Responsable` | 44 | `HAS_TASK` | 213 |
| `Task` | 173 | `HAS_SINISTRE` | 490 |
| `Sinistre` | 490 | `HAS_ELEMENT` | 1,948 |
| `Element` | 734 | | |
| **Total** | **1,500** | **Total** | **2,761** |

The manuscript reports 1,774 stored class assignments across 734 ontology-annotated entities (approximately 2.42 assignments per entity). LLM variability, knowledge graph merge behavior, data versions, alias normalization, and implementation changes may affect reproduced counts. For a release, report the actual anonymized rerun results alongside the original reference statistics.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Neo4j or PostgreSQL initialization fails | Inspect `docker compose logs neo4j db`; check port conflicts, volume permissions, plugin initialization and credentials. |
| Connection to Ollama fails | Verify the host server, the local model tag, `ollama_host`, and container-to-host connectivity. |
| `relation "calls" does not exist` | Initialize the PostgreSQL call-history table as described above. |
| Missing contact columns | Adapt the legacy contact-property code to the anonymized workbook, without recovering private contact values. |
| Unexpected duplicate project nodes | Check the pseudonym mapping and consistent normalization of both data sources. |
| LLM response validation errors | Check the prompt and Pydantic JSON schema for consistency and inspect local errors. |
| No or few `Element` nodes | Verify the model responses, ontology summaries, Turtle parsing and positive class assignments. |
| Queries return no rows | Confirm actual project/lot names, ontology identifiers, and graph completion. |

## Limitations and scope

- The original raw industrial PDFs and original populated KG are not part of the reproducibility package.
- The framework does not infer actual defect causality, assess contractual liability, or validate the identity of physical components.
- Ontology assignments are contextual LLM outputs, not formally validated ontology axioms. No OWL reasoning, automatic consistency checking, conflict resolution or ontology alignment is implemented in the reported workflow.
- The evaluation is exploratory. No independently annotated reference corpus, extraction precision/recall/F1, or comparison against a non-ontology-guided baseline is reported.
- Individual source-row/document provenance and per-occurrence class-assignment provenance are not represented in the current graph schema.
- The codebase includes additional CamemBERT/pgvector functions, PDF vectorization, and experimental retrieval utilities. These are not part of the reported graph feasibility assessment. `main.py` does not train a CamemBERT model or populate vector tables by default. PostgreSQL remains necessary for the application's connection and call-history mechanism.

## Data availability and licensing

The repository distributes the implementation, anonymized XLSX inputs, system prompts, ontology descriptions, Turtle ontology files, and the ten query examples below. The unredacted source materials, original populated graph, local logs, and private model-call histories must not be distributed.

For blind review, do not include author identities, identifying repository links, original project/company identifiers, unredacted contact details or institutional paths in the distributed artifact. Review all files and commit history before sharing the anonymized repository.

The current snapshot does not contain a repository-level `LICENSE` file. No blanket license is asserted for the code or datasets here. Refer to the attribution and licensing metadata in third-party ontology files and obtain any required permission to redistribute externally provided ontologies and anonymized industrial data. Add the approved software and dataset licenses before the final public release.

## Appendix: implemented Cypher queries

Execute these queries individually in Neo4j Browser after constructing and validating the graph. Use actual project aliases from the rebuilt graph. For example, the following are illustrative Browser parameters, **not** a verified mapping to a particular original project or contractor:

```cypher
:param project => 'PROJ 1';
:param waterproofingLot => 'ETANCHÉITÉ';
:param excludedCompany => null;
```

For A2, a null exclusion includes all companies; provide the verified pseudonymous company substring if the original exclusion should be reproduced. A6, B4, B6, E1 and E2 may require different project parameters according to the original evaluation case. The example queries use the implemented graph's labels, relationship directions and property names.

### A2. Which work packages are systematically subcontracted and most commonly associated with complications?

```cypher
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN
l.name AS lot,
COUNT(DISTINCT s) AS sinistresCount,
COUNT(DISTINCT CASE WHEN (r.entreprise IS NULL OR $excludedCompany IS NULL OR NOT r.entreprise CONTAINS $excludedCompany) THEN r END) AS responsablesCount

ORDER BY sinistresCount DESC;
```

### A6. Which contractor carried out the waterproofing work package on construction project X, and is this contractor involved in similar incidents on other projects?

```cypher
MATCH (c:Chantier)-[:HAS_LOT]->(l:Lot)-[:HAS_RESPONSABLE]->(r:Responsable)
MATCH (r2:Responsable)<-[:HAS_RESPONSABLE]-(l2:Lot)<-[:HAS_LOT]-(c2:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s)
MATCH (l2:Lot)-[:HAS_TASK]->(t)

WHERE c.name=$project AND l.name= $waterproofingLot AND r.entreprise= r2.entreprise

RETURN  r2.entreprise AS responsible, c2.name AS chantier, l2.name AS lot, s.desc AS damage,  s.date AS date

ORDER BY responsible, chantier, lot, damage, date DESC;
```

### B1. Which types of claims are the most frequently recorded in the database?

```cypher
MATCH (s:Sinistre)-[r:HAS_ELEMENT]-(e:Element)
WHERE ANY(ontclass IN e.ontclasses WHERE ontclass ENDS WITH "#Damage")
RETURN e.name AS element, COUNT(DISTINCT r) AS sinistresCount
ORDER BY sinistresCount DESC;
```

### B2. Can a typology of claims be established according to work package or building type?

```cypher
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (ex:Element)<-[:HAS_ELEMENT]-(s:Sinistre)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN DISTINCT ex.name AS element, l.name AS lot

ORDER BY lot, element;
```

### B3. Do recurring defects affect specific building components (e.g., roofing, foundations, utility networks)?

```cypher
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[r:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN e.name AS element, COUNT(r) AS relatedSinistres

ORDER BY relatedSinistres DESC ,element;
```

### B4. Which claims have been recorded for construction project X, and on what dates did they occur?

```cypher
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)

WHERE c.name = $project

RETURN s.desc AS sinistre, s.date AS sinistreDate

ORDER BY sinistreDate
```

### B6. Is claim X, affecting building Y, located in an area exposed to external hazards (e.g., rainfall, frost, ground settlement)?

```cypher
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[:HAS_ELEMENT]-(e:Element)

WHERE c.name=$project
AND  (
        ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
        OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
    )

RETURN s.desc AS sinistre, e.name AS location

ORDER BY sinistre;
```

### C2. Are specific contractors or work packages consistently associated with recurring defects?

```cypher
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN r.entreprise AS responsable, l.name AS lot, COUNT(DISTINCT e) AS linkingElement

ORDER BY  linkingElement DESC
```

### E1. How many distinct claims have affected building X, and what are their types and locations?

```cypher
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)

WHERE c.name = $project

RETURN s.desc AS sinistre, s.date AS sinistreDate

ORDER BY sinistreDate
```

### E2. Are the claims concentrated within a specific area of the building?

```cypher
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[rr:HAS_ELEMENT]-(e:Element)
WHERE c.name=$project
    AND  (
            ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/dot#DamageArea")
        )

RETURN e.name AS damageArea, COUNT(rr) AS occurances
ORDER  BY occurances DESC
```


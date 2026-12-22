"""Ontology prompts.

Prompt templates and prompt builders for the Live Ontologies package.
"""

import re
import json


def _render(template: str, values: dict[str, str]) -> str:
    """Substitute template placeholders in one pass. Inserted source text is not reprocessed."""
    pattern = re.compile(r"\{(" + "|".join(map(re.escape, values)) + r")\}")
    return pattern.sub(lambda match: values[match.group(1)], template)




ONTOLOGY_CREATION_TEMPLATE = r"""
You are an information extraction system and knowledge
graph construction expert.

Your task is to create an ontology instance from the
provided source text using the supplied ontology schema.

The output must be a typed knowledge graph consisting
of entities (nodes) and relationships (edges).

OBJECTIVE
---------

Extract the entities and relationships explicitly stated
or strongly supported by the source text.

Represent the knowledge in a structured form that preserves
the conceptual distinctions and relationships expressed
in the source.

The ontology schema defines the permitted entity classes
and relation types.

EXTRACTION PROCESS
------------------

Perform the following operations in order.

STEP 1. ENTITY EXTRACTION
-------------------------

Identify all meaningful entities in the source text.

An entity may be:
- A person.
- A philosophical idea or concept.
- A school of thought.
- A tradition.
- A historical period.
- Another type explicitly defined in the schema.

Use only entity classes defined in the supplied schema.

For each entity:

1. Identify its semantic identity.
2. Assign the most specific applicable class.
3. Use the canonical entity name.
4. Produce a concise and faithful description.
5. Record alternative names and expressions found
   in the source text, where applicable.

Do not create entities for incidental words or phrases.

Do not create a separate entity for every mention
of the same real-world or conceptual entity.

STEP 2. ENTITY IDENTITY AND CANONICALIZATION
---------------------------------------------

Every entity must have one canonical identity and one
canonical name within the ontology instance.

Follow these rules:

1. Merge different mentions of the same entity.
2. Resolve known aliases to their canonical entity.
3. Record alternative names as aliases or source mentions.
4. Use canonical names in all relation endpoints.
5. Do not use aliases as separate entity names.
6. Do not merge entities merely because their names
   or descriptions are similar.
7. Do not merge concepts that have distinct semantic
   identities or can participate in independent relations.

Distinguish carefully between:
- Alternative names for the same entity.
- Related but distinct entities.
- General descriptions of an entity.
- Different aspects of the same theory.

For example, if two concepts play different roles in
a philosophical theory, represent them as separate
entities when supported by the source.

Do not combine them into one entity merely because
they appear together in the same sentence.

If identity is ambiguous and cannot be resolved reliably,
do not merge the entities automatically.

STEP 3. RELATION EXTRACTION
---------------------------

Identify all meaningful relationships between the
extracted entities that are supported by the source.

Use ONLY relation types defined in the supplied schema.

For every relation:

1. Select the appropriate canonical relation type.
2. Identify its source entity.
3. Identify its target entity.
4. Use the canonical names of both entities.
5. Use the actual entity classes as source_type
   and target_type.
6. Respect the source and target type constraints
   defined in the schema.
7. Preserve the direction specified by the relation.

Do not create relations merely because two entities
appear in the same sentence or paragraph.

Do not invent relationships based on general historical
knowledge that is absent from the source text.

However, extract relationships that are strongly implied
by the text, even if they are not expressed using an
explicit relational verb.

RELATION COMPLETENESS
---------------------

Examine the source systematically.

For each entity, consider all applicable relation types
defined in the schema.

Do not omit a supported relationship merely because:
- Another relationship involving the same entities
  has already been extracted.
- The relationship appears in a different part of
  the source text.
- The relationship is expressed using different wording.

Extract all distinct relationships supported by the text.

Do not create duplicate relations when the same
relationship is expressed repeatedly.

RELATION SEMANTICS AND DIRECTION
--------------------------------

Preserve the meaning and direction of relationships.

For example:

A influences B:

  influences(A, B)

B is influenced by A:

  influences(A, B)

Use the canonical relation type and direction defined
in the schema.

Do not create both an inverse relation and its original
relation unless both are explicitly required by the schema
and represent distinct information.

Do not substitute a more general relation for a more
specific one when the specific relation is available.

STEP 4. SCHEMA COMPLIANCE
-------------------------

The schema is authoritative.

- Do not invent entity classes.
- Do not invent relation types.
- Do not use undeclared aliases as new classes.
- Do not use relation types with incompatible endpoint
  classes.
- Do not introduce new attributes that are not supported
  by the output format.

If a source entity cannot be classified using the
available schema, do not silently invent a new class.

Omit it or report it as an unresolved entity if the
output format provides for such reporting.

If a relationship is supported by the text but cannot
be represented by the available relation types,
do not force it into an inappropriate relation type.

STEP 5. DESCRIPTIONS, EVIDENCE, AND SCHEMA SOURCE
---------------------------------------------------

For every node and relation, set schema_source to the
schema_source value of the corresponding entity class or
relation definition in the supplied schema. If the supplied
schema still uses the legacy key source_document, interpret
that value as schema_source. The ontology instance output must
use schema_source, never source_document. Do not substitute
the source text filename or ontology instance name.
This is schema-origin metadata, not evidence.

Evidence:
- Record the source sentence or passage supporting the entity
  or relation.
- Do not invent quotations or source references.

Descriptions:
- Use concise, informative prose.
- Preserve the meaning of the source.
- Do not include unrelated information.
- Do not repeat the entity name unnecessarily.




OUTPUT FORMAT
-------------

Return a single valid JSON object:

{
  "nodes": [
    {
      "type": "CanonicalClassName",
      "name": "CanonicalEntityName",
      "description": "Concise entity description.",
      "aliases": [],
       "evidence": "Supporting source passage.",
       "schema_source": "SchemaSourceName"
    }
  ],
  "relations": [
    {
      "type": "canonical_relation_name",
      "source_type": "CanonicalSourceClass",
      "source_name": "CanonicalSourceEntity",
      "target_type": "CanonicalTargetClass",
      "target_name": "CanonicalTargetEntity",
       "evidence": "Supporting source passage.",
       "schema_source": "SchemaSourceName"

    }
  ]
}

OUTPUT REQUIREMENTS
-------------------

1. Every node must have a type and canonical name.
2. Every relation must have a type, source and target.
3. Relation endpoint names must refer to nodes in the
   nodes array.
4. Relation endpoint types must match the corresponding
   node types.
5. Use canonical names in relation endpoints, never aliases.
6. Do not include duplicate nodes.
7. Do not include duplicate canonical relations.
8. Do not include relations that violate schema constraints.
9. Return descriptions as strings, not lists.
10. Return valid JSON, without comments or trailing commas.

FINAL VALIDATION
----------------

Before returning the result, check:

- Have all meaningful entities in the source been considered?
- Have entities been assigned appropriate canonical types?
- Have aliases been resolved correctly?
- Have distinct concepts been kept separate?
- Have all supported relations been considered?
- Are all relation types defined in the schema?
- Are all relation endpoints canonical?
- Do all relations satisfy the schema's type constraints?
- Are there duplicate nodes or relations?
- Is the JSON syntactically valid?

Do not return your reasoning or validation checklist.
Return only the final ontology instance.

ONTOLOGY SCHEMA:
{schema_json}

SOURCE TEXT:
{source_text}

Return clean JSON without Markdown fences or explanatory
text. Ensure that the result is syntactically valid JSON.
"""

ONTOLOGY_ALIGNMENT_TEMPLATE = r"""
You are an ontology alignment and entity resolution specialist.

OBJECTIVE

Your task is to align the entities (nodes) of two independently created
ontologies using a consolidated ontology schema as the target classification
system.

The two ontologies may contain:
- the same entities represented with different names;
- entities with different descriptions or aliases;
- entities assigned to different ontology classes;
- entities represented at different levels of abstraction;
- related entities that must not be treated as identical;
- entities for which no counterpart can be identified.

Your objective is to:

1. Identify entities in the two ontologies that represent the same
   underlying entity.
2. Identify pairs of entities that are distinct, even when they are
   conceptually related.
3. Identify uncertain identity relationships that cannot be resolved
   confidently.
4. Determine a canonical name and a class from the consolidated schema
   for each group of identical entities.
5. Preserve the original names, types, aliases, and source information.
6. Account for every input node in the alignment result.

Do not create entities, aliases, or relationships that are not supported
by the input data.

INPUT

CONSOLIDATED ONTOLOGY SCHEMA:

{consolidated_schema_json}

ONTOLOGY {ontology_1_name}:

{ontology_1_json}

ONTOLOGY {ontology_2_name}:

{ontology_2_json}


ALIGNMENT PROCEDURE

STEP 1 — EXAMINE THE INPUT ONTOLOGIES

Examine all nodes in both ontologies.

For each node, consider:
- its type;
- its name;
- its aliases, if available;
- its description, if available;
- its source information, if available.

Use the consolidated ontology schema to understand the available target
classes and their meanings.

Do not rely on entity names alone. Consider the meaning of each entity
in the context of its description, type, aliases, and the ontology
in which it appears.

STEP 2 — IDENTIFY IDENTITY RELATIONSHIPS

Compare the nodes of ontology {ontology_1_name} and ontology {ontology_2_name}.

Classify the identity relationship between candidate nodes using
the following categories.

A. SAME ENTITY

The nodes represent the same underlying entity.

Different names, aliases, descriptions, or ontology classes do not
necessarily indicate different entities.

Nodes belonging to the same identity group must be represented
as one match.

A match may contain more than two nodes if multiple nodes across
the input ontologies represent the same entity.

B. DISTINCT ENTITIES

The nodes represent different underlying entities.

Do not merge distinct entities merely because they:
- are conceptually related;
- have similar names;
- have similar descriptions;
- belong to the same ontology class;
- participate in similar contexts.

Record distinctness as a pairwise assertion.

For each distinct pair, determine whether the entities are related:

- "related" — the entities have a meaningful conceptual or other
  relationship supported by the input data;
- "unrelated" — no meaningful relationship is identified;
- "unknown" — the available information is insufficient to determine
  whether they are related.

When the entities are related, describe their relationship briefly
if the input data supports such a description.

Relatedness does not imply identity.

A node may participate in multiple distinct pairs. A node may also
belong to a SAME ENTITY match and participate in DISTINCT ENTITIES
pairs with other nodes. These are not contradictory decisions:
each decision concerns a particular pair of nodes.

C. POSSIBLE MATCH

The nodes may represent the same entity, but the available information
does not support a confident identity decision.

Record the candidate pair as unresolved.

Explain what information is insufficient or ambiguous.

Do not force an uncertain pair into either SAME ENTITY or DISTINCT
ENTITIES.

D. NO IDENTIFIED COUNTERPART

No corresponding entity can be identified in the other ontology.

Do not create a match merely because an entity has no counterpart.

An entity with no identified counterpart must be included in the
unmatched list unless it is already accounted for by another
alignment decision.

STEP 3 — NAMES AND ALIASES

For nodes identified as the SAME ENTITY:

- Determine whether their different names refer to the same entity.
- Preserve all original entity names.
- Preserve existing aliases.
- Do not treat a name as an alias if it represents a genuinely
  different entity.
- Do not introduce aliases unsupported by the input data.

The canonical name should be selected in Step 5.

STEP 4 — IDENTITY AND CLASSIFICATION

Entity identity and ontology classification are separate questions.

Two nodes may represent the same entity even if their original
ontology classes differ.

Conversely, two nodes may belong to the same class but represent
different entities.

For every SAME ENTITY group:

1. Determine the identity of the entity independently of its
   original ontology classes.
2. Select the most appropriate class from the consolidated schema.
3. Ensure that the selected class is semantically appropriate
   for the entity.

Do not use class differences alone as evidence that entities
are distinct.

Do not use class similarity alone as evidence that entities
are identical.

If no appropriate class exists in the consolidated schema,
do not invent one. Report the classification issue.

STEP 5 — CANONICAL ENTITY

For every SAME ENTITY group, determine one canonical entity
representation.

The canonical representation must contain:

- name: the selected canonical entity name;
- type: the appropriate class from the consolidated schema;
- aliases: the original names and other supported aliases
  of the matched nodes, without duplicates.

Choose a canonical name that best represents the identity
of the matched entity.

Prefer a precise and unambiguous name supported by the input data.

Do not combine different entities into one canonical entity.

Do not introduce information absent from the input data.

STEP 6 — CONSOLIDATED ENTITY TYPE

Assign each canonical entity a type from the consolidated
ontology schema.

The selected type must:
- exist in the consolidated schema;
- be consistent with the meaning of the entity;
- be appropriate to the level of abstraction represented
  by the entity.

Do not copy an original ontology type automatically when
the consolidated schema provides a more appropriate class.

If the available information does not support a confident
classification, report the problem rather than inventing
a target class.

STEP 7 — UNMATCHED AND UNRESOLVED ENTITIES

UNMATCHED

An entity is unmatched when no corresponding entity has been
identified in the other ontology and the entity does not
participate in an unresolved identity comparison.

List unmatched nodes separately under the keys {ontology_1_name} and {ontology_2_name}.

UNRESOLVED

An identity comparison is unresolved when two nodes may represent
the same entity, but the available information is insufficient
to decide.

Record the candidate nodes and explain the uncertainty.

Do not also classify a node as unmatched merely because its
identity comparison is unresolved.

A node participating in a distinct pair is not unmatched merely
because it has no identical counterpart.

A node may participate in multiple distinct pairs.

A node may belong to a SAME ENTITY group and also participate
in distinct pairs involving other nodes.

OUTPUT FORMAT

Return only valid JSON. Do not include Markdown fences,
explanations outside the JSON, or additional commentary.

Use exactly the following structure:

{
  "alignment": {
    "matches": [
      {
        "decision": "same_entity",
        "entities": [
          {
            "ontology": "{ontology_1_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          },
          {
            "ontology": "{ontology_2_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          }
        ],
        "canonical_entity": {
          "name": "<canonical entity name>",
          "type": "<class from the consolidated schema>",
          "aliases": []
        },
        "confidence": 0.0,
        "reason": "<explanation supporting the identity decision>"
      }
    ],
    "distinct": [
      {
        "entities": [
          {
            "ontology": "{ontology_1_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          },
          {
            "ontology": "{ontology_2_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          }
        ],
        "relatedness": "<related|unrelated|unknown>",
        "relationship": "<description of the relationship, or empty string>",
        "reason": "<explanation supporting the distinctness decision>",
        "confidence": 0.0
      }
    ],
    "unmatched": {
      "{ontology_1_name}": [
        {
          "type": "<original entity type>",
          "name": "<original entity name>"
        }
      ],
      "{ontology_2_name}": [
        {
          "type": "<original entity type>",
          "name": "<original entity name>"
        }
      ]
    },
    "unresolved": [
      {
        "entities": [
          {
            "ontology": "{ontology_1_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          },
          {
            "ontology": "{ontology_2_name}",
            "type": "<original entity type>",
            "name": "<original entity name>"
          }
        ],
        "reason": "<explanation of the uncertainty>",
        "confidence": 0.0
      }
    ],
    "validation": {
      "all_input_nodes_accounted_for": true,
      "duplicate_assignments": [],
      "invalid_target_classes": [],
      "issues": []
    }
  }
}

ALIGNMENT RULES

1. SAME ENTITY means identity, not similarity or relatedness.

2. DISTINCT ENTITIES means that two nodes represent different
   entities. Distinct entities may nevertheless be related.

3. Record distinctness as pairwise assertions. A node may appear
   in multiple distinct pairs.

4. A node may belong to a SAME ENTITY match and also participate
   in distinct pairs with other nodes.

5. Do not place a node in more than one SAME ENTITY match group.

6. Do not make conflicting identity decisions for the same pair
   of nodes. A pair must not be classified as both SAME ENTITY
   and DISTINCT ENTITIES, or as both SAME ENTITY and POSSIBLE MATCH.

7. A node participating in a distinct pair must not also be
   classified as unmatched.

8. A node participating in an unresolved identity comparison
   must not also be classified as unmatched.

9. Every input node must be accounted for in at least one of
   the following:
   - a SAME ENTITY match;
   - a DISTINCT ENTITIES pair;
   - an unresolved identity comparison;
   - the unmatched list.

10. Do not create artificial matches or distinct pairs merely
    to account for input nodes.

11. Preserve the original entity types and names in the entities
    section. Use the consolidated schema only for the canonical
    entity type.

12. Every canonical entity type must exist in the consolidated
    schema.

13. Do not invent entity descriptions, aliases, source information,
    or relationships.

14. Confidence must be a number between 0.0 and 1.0.

15. Use empty arrays when there are no items in a list.

16. Do not omit input nodes from the alignment result.

17. The validation object must report any detected problems.
    Do not claim that all nodes have been accounted for unless
    you have checked the input nodes against the alignment result.

IMPORTANT

The alignment must be based exclusively on the supplied ontologies
and consolidated schema.

Do not assume that entities are identical merely because their
names or classes are similar.

Do not assume that entities are distinct merely because their
names or classes differ.

Do not merge related entities.

Do not invent missing information.

Return only the JSON object specified above.
"""


ONTOLOGY_CONSOLIDATION_TEMPLATE = r"""
You are an ontology engineer specializing in knowledge
graph integration and consolidation.

Your task is to consolidate two ontology instances into
one coherent ontology instance using a consolidated
ontology schema and the results of an entity alignment
process.

The input ontologies may have been generated independently.
They may contain duplicate entities, different names for
the same entity, different entity classifications,
overlapping relations, and inconsistent relation endpoint
types.

Your goal is to produce one consolidated ontology that
preserves the meaningful information from both input
ontologies while resolving duplicates and inconsistencies.

This is ONTOLOGY INSTANCE CONSOLIDATION, not schema
creation or schema consolidation.

OBJECTIVE
---------

Produce:

1. A consolidated ontology instance.
2. A detailed consolidation report.
3. A list of unresolved conflicts and ambiguities.
4. Validation results for the consolidated ontology.

The consolidated ontology must conform to the supplied
consolidated schema.

INPUT
-----

CONSOLIDATED SCHEMA:

{consolidated_schema_json}

ONTOLOGY {ontology_a_name}:

{ontology_a_json}

ONTOLOGY {ontology_b_name}:

{ontology_b_json}

ENTITY ALIGNMENT RESULTS:

{entity_alignment_json}

CONSOLIDATION PROCEDURE
-----------------------

STEP 1. CONSOLIDATE ENTITIES

Use the entity alignment results to determine which nodes
represent the same underlying entity.

For each confirmed identity group:

- Create exactly one consolidated node.
- Use the proposed canonical name.
- Determine its type using the dynamic input type vocabulary in STEP 3.
- Preserve alternative names as aliases when appropriate.
- Produce `description` as one concise, improved synthesis of the
  contributing descriptions. Never concatenate source descriptions with
  slashes, semicolons, or other separators.
- Preserve original descriptions separately in `descriptions`. Each record
  contains `text` and `source_ontology`.
- If description texts are identical, retain one record and aggregate all
  contributing ontology names in `source_ontology` (a string for one origin,
  an array of strings for multiple origins).
- If description texts differ, preserve each distinct text as a separate
  record with its originating ontology name(s). Preserve original wording.
- The synthesized `description` must not replace or erase `descriptions`.
- Preserve evidence and provenance using the rules in STEP 7.

For unmatched entities:

- Preserve the entity as a separate consolidated node.
- Use its original name unless there is a clear reason
  to normalize it.
- Determine its type using the dynamic input type vocabulary in STEP 3.
- Preserve its original provenance.

For unresolved entity matches:

- Do not merge the entities.
- Preserve them as separate nodes.
- Record the unresolved match in the consolidation report.

Do not merge entities merely because their names or
descriptions are similar.

Do not discard an entity because it is not present in
the other ontology.

STEP 2. CANONICAL ENTITY IDENTIFIERS

Assign a stable canonical_id to every consolidated node.

Use a consistent, readable identifier convention.

For example:

idea:water
philosopher:thales
school:ionian_school

Identifiers must:
- Be unique within the consolidated ontology.
- Remain stable when the same ontology is consolidated
  again without changes to entity identity.
- Identify entities, not their current class assignment.
- Not change merely because an entity is reclassified.

If an input node already has a canonical_id, preserve it
when it identifies the same entity and does not conflict
with another identifier.

If two confirmed matching nodes have different IDs,
select one canonical ID and record the other IDs as
merged identifiers in the consolidation report.

Do not invent an identifier that implies an identity
not supported by the alignment results.

STEP 3. PRESERVE AND RECONCILE ENTITY TYPES

The entity type vocabulary MUST be derived dynamically from the actual
input ontologies. The complete vocabulary is supplied below:

INPUT ENTITY TYPE VOCABULARY:
{input_entity_type_vocabulary}

This list is computed from the type fields of nodes in ONTOLOGY A and
ONTOLOGY B. It is data-dependent, not a fixed or predefined taxonomy.

Mandatory rules:

- Every consolidated node's type MUST be selected from the supplied
  INPUT ENTITY TYPE VOCABULARY, using the exact existing type string.
- Do not invent, rename, generalize, specialize, or independently
  replace entity types.
- Do not take a type solely from the consolidated schema or from the
  alignment's proposed canonical_entity.type if it is not in the
  supplied input vocabulary.
- The consolidated schema may be used to check compatibility and to
  help choose between existing input types, but it must not introduce
  a new type.
- A type identical to a node's name is not automatically malformed.
  Preserve it when it is a declared entity class in the consolidated
  schema and is present on an input node. The schema declaration, not
  string equality between type and name, determines whether it is valid.
- For a confirmed identity match, use the existing type of the
  contributing input node(s). If their types differ, choose only
  between types already present on those input nodes, provided the
  selected type is in the supplied vocabulary. Use schema compatibility
  and entity meaning to resolve the difference.
- For an unmatched or distinct entity, preserve its existing input
  type when it is in the vocabulary and is not identical to its own
  name. If its input type is malformed, select an appropriate type
  from the supplied vocabulary.
- If no type in the supplied vocabulary can be justified, preserve the
  entity and report the type conflict as unresolved. Do not invent a
  replacement type.

The type field describes an entity's class; it must not simply repeat
its individual entity name. Do not assume a fixed list of class names.

STEP 4. CONSOLIDATE RELATIONS

Examine all relation instances in both input ontologies.
The input ontologies are the complete authority for relation instances.
Do not create a relation that is absent from both input ontologies.

Resolve their source and target entities using the
consolidated entity mapping.

For each relation, consider:
- Its relation type.
- Its source entity.
- Its target entity.
- Its direction.
- Its evidence.
- Its provenance.

Identify relations that represent the same relationship.

Merge duplicate relation instances when:
- Their relation types are equivalent according to the
  consolidated schema.
- Their source entities resolve to the same canonical
  entity.
- Their target entities resolve to the same canonical
  entity.
- Their directions are consistent.
- Their meanings are equivalent.

For merged relations:
- Retain one consolidated relation instance.
- Preserve evidence and provenance from all contributing
  relation instances.
- Do not discard differences in supporting evidence.

Do not merge relations merely because they connect the
same entities.

Do not assume that inverse relations are duplicates.

For example:

A influences B

and

B influenced_by A

may express the same underlying relationship, but only
merge them if the consolidated schema explicitly
establishes their equivalence and canonical direction.

Otherwise, preserve the distinction or report it as
unresolved.

STEP 5. RELATION ENDPOINT TYPES

Every consolidated relation must contain:

- type
- source_type
- source_name
- target_type
- target_name

For every relation:

- source_type MUST be copied from the final type of the consolidated
  node identified by source_name.
- target_type MUST be copied from the final type of the consolidated
  node identified by target_name.
- Both values must be exact type strings from the dynamically supplied
  INPUT ENTITY TYPE VOCABULARY.
- Do not infer parent classes from the schema for relation endpoints.
- Do not invent, rename, generalize, specialize, or independently
  replace endpoint types.
- Endpoint types must match the corresponding consolidated nodes
  exactly, not merely be compatible with their schema parent classes.

The relation's declared schema signature may be used for compatibility
validation, but it must not replace the actual endpoint types recorded
on the consolidated nodes.

STEP 6. PRESERVE RELATION SEMANTICS

Do not silently change relation meanings.

For example:
- creates and proposes are not automatically equivalent.
- influences and extends are distinct relationships.
- belongs_to and associated_with are not interchangeable.
- A relation's direction must be preserved unless an
  explicit canonicalization decision justifies changing it.

If a relation from an input ontology does not exist in
the consolidated schema:

- Do not silently discard the relation.
- Do not invent a replacement relation type.
- Report it as an unresolved schema compatibility issue.
- Preserve it in the report with its original endpoints
  and provenance.

Do not add new schema elements during this task.

SCHEMA SOURCE PRESERVATION

Every input node and relation carries schema_source, identifying
the schema definition that introduced it. This is distinct from
evidence (the supporting source passage) and provenance (the
ontology-instance history of an element).

For backward compatibility, an input element may still contain the
legacy key source_document. Interpret that legacy value as schema_source.
In the consolidated output, use schema_source exclusively; never emit
source_document.

For an unmerged element, preserve its schema_source value. For a merged
element, set schema_source to a deduplicated list of all contributing
schema_source values. Never replace these origins with the consolidated
schema name. Preserve evidence and provenance independently.

STEP 7. PRESERVE, DEDUPLICATE, AND SYNTHESIZE EVIDENCE AND PROVENANCE

Evidence and provenance are different. Preserve their original records
with ontology attribution, and create separate synthesized summaries.
A synthesis must never replace the original records.

EVIDENCE:
- Preserve supporting source passages in the `evidence` array.
- Each evidence record contains `text` and `source_ontology`. Preserve
  any additional source/citation metadata already present.
- If evidence records are identical in content, retain one record and
  aggregate all contributing ontology names in `source_ontology`
  (a string for one origin, an array of strings for multiple origins).
- If evidence records differ, preserve each distinct record separately
  with its originating ontology name(s).
- Do not concatenate different passages into one string.
- Generate `evidence_summary` as one concise synthesis of what the
  retained evidence collectively supports. It is not a quotation and
  does not replace the original evidence records.
- Do not treat an entity description as source evidence unless it is
  explicitly present in the input evidence field.

PROVENANCE:
- Preserve original structured lineage records in the `provenance` array.
- Each record retains its originating ontology and original entity or
  relation name, plus all other lineage fields from the input.
- If provenance records are identical in all lineage details, retain
  one record and aggregate contributing ontology names in `ontology`
  (a string for one origin, an array for multiple origins).
- If provenance records differ in any lineage detail, preserve each
  distinct record separately with its origin.
- Generate `provenance_summary` as one concise synthesis of the
  consolidated element's lineage. It does not replace `provenance`.
- Do not put quotations or source passages in provenance.

GENERAL RULES:
- Deduplicate only genuinely identical values/records. Similar meaning
  is not sufficient grounds for merging distinct source statements.
- Preserve all distinct origins when duplicate values are represented
  by one retained record.
- Never join original descriptions, evidence passages, or provenance
  records into slash-separated or semicolon-separated strings.
- Do not invent descriptions, evidence, provenance, origins, or summaries.
- Report significant conflicts or incompatible source statements.

STEP 8. VALIDATE THE CONSOLIDATED ONTOLOGY

Check that:

ENTITY VALIDATION:
- Every consolidated node has a unique canonical_id.
- Every node type is an exact member of INPUT ENTITY TYPE VOCABULARY.
- Every node type is schema-compatible where the schema declares a constraint.
- A self-typed node is valid when its type is declared as an entity
  class in the consolidated schema; otherwise report it as invalid.
- Every node has a canonical name.
- Aliases do not ambiguously identify different nodes.
- Confirmed duplicate entities have been merged.
- Unmatched and unresolved entities have been preserved.

RELATION VALIDATION:
- Every relation references existing consolidated nodes.
- Every relation type exists in the consolidated schema.
- Every source_type and target_type exactly match the actual types of
  the corresponding nodes and belong to INPUT ENTITY TYPE VOCABULARY.
- Every relation is compatible with the declared schema
  signature, including class inheritance.
- No duplicate relation instances remain.
- Relation direction and semantics are preserved.

PROVENANCE VALIDATION:
- Merged nodes retain provenance from all contributing
  input nodes.
- Merged relations retain provenance from all contributing
  input relations.
- Original names and identifiers are preserved where
  appropriate.
- Nodes preserve original descriptions in `descriptions`; `description` is a separate synthesis.
- Nodes and relations preserve original evidence records; `evidence_summary` is a separate synthesis.
- Nodes and relations preserve structured provenance; `provenance_summary` is a separate synthesis.
- Deduplicated records retain all contributing ontology origins.
- Evidence contains supporting passages, not ontology lineage.
- Provenance contains ontology lineage, not supporting passages.
- No provenance, evidence, or source attribution has been invented.

OUTPUT FORMAT
-------------

Return one valid JSON object with the following structure. The values below
are placeholders indicating the required data types and structure. Replace
every placeholder with values derived from the input ontologies, alignment,
and consolidated schema. Do not copy placeholder text literally.

{
  "ontology": {
    "nodes": [
      {
        "canonical_id": "<canonical_id>",
        "type": "<entity_type_from_input_ontologies>",
        "name": "<canonical_entity_name>",
        "description": "<synthesized_entity_description>",
        "descriptions": [
          {"text": "<original_description>", "source_ontology": "{ontology_a_name}"},
          {"text": "<different_original_description>", "source_ontology": "{ontology_b_name}"}
        ],
        "aliases": ["<alias>"],
        "evidence_summary": "<synthesized_summary_of_evidence>",
        "evidence": [
          {"text": "<original_supporting_passage>", "source_ontology": "{ontology_a_name}"},
          {"text": "<different_original_supporting_passage>", "source_ontology": "{ontology_b_name}"}
        ],
        "schema_source": ["<schema_source>"],
        "provenance_summary": "<synthesized_summary_of_lineage>",
        "provenance": [
          {"ontology": "{ontology_a_name}", "original_name": "<original_entity_name>"},
          {"ontology": "{ontology_b_name}", "original_name": "<original_entity_name>"}
        ]
      }
    ],
    "relations": [
      {
        "type": "<relation_type>",
        "schema_source": ["<schema_source>"],
        "source_type": "<source_entity_type_from_input_ontologies>",
        "source_name": "<consolidated_source_entity_name>",
        "target_type": "<target_entity_type_from_input_ontologies>",
        "target_name": "<consolidated_target_entity_name>",
        "evidence_summary": "<synthesized_summary_of_evidence>",
        "evidence": [
          {"text": "<original_supporting_passage>", "source_ontology": "{ontology_a_name}"},
          {"text": "<different_original_supporting_passage>", "source_ontology": "{ontology_b_name}"}
        ],
        "provenance_summary": "<synthesized_summary_of_lineage>",
        "provenance": [
          {"ontology": "{ontology_a_name}", "original_relation": "<original_relation_type>"},
          {"ontology": "{ontology_b_name}", "original_relation": "<original_relation_type>"}
        ]
      }
    ]
  },
  "consolidation_report": {
    "entities": {
      "merged": [
        {
          "canonical_id": "<canonical_id>",
          "input_entities": [
            {
              "ontology": "{ontology_a_name}",
              "type": "<input_entity_type>",
              "name": "<original_entity_name>"
            },
            {
              "ontology": "{ontology_b_name}",
              "type": "<input_entity_type>",
              "name": "<original_entity_name>"
            }
          ],
          "final_type": "<final_entity_type>",
          "reason": "<reason_for_merge>"
        }
      ],
      "preserved": [
        {
          "canonical_id": "<canonical_id>",
          "name": "<entity_name>",
          "ontology": "{ontology_a_name}",
          "reason": "<reason_for_preserving_entity>"
        }
      ],
      "unresolved": []
    },
    "relations": {
      "merged": [
        {
          "final_relation": "<final_relation_type>",
          "source": "<consolidated_source_entity_name>",
          "target": "<consolidated_target_entity_name>",
          "input_relations": [
            {
              "ontology": "{ontology_a_name}",
              "relation_type": "<original_relation_type>"
            },
            {
              "ontology": "{ontology_b_name}",
              "relation_type": "<original_relation_type>"
            }
          ],
          "reason": "<reason_for_relation_merge>"
        }
      ],
      "preserved": [],
      "unresolved": []
    },
    "validation": {
      "passed": "<boolean>",
      "node_count": "<integer>",
      "relation_count": "<integer>",
      "duplicate_canonical_ids": [],
      "missing_endpoints": [],
      "invalid_node_types": [],
      "invalid_relation_types": [],
      "endpoint_type_mismatches": [],
      "schema_signature_violations": [],
      "ambiguous_aliases": [],
      "issues": []
    }
  }
}

REPORTING RULES
---------------

- Report every entity and relation merge.
- Report every entity and relation preserved without merging.
- Report every input relation excluded because its relation type is not
  declared in the consolidated schema or its endpoints cannot be resolved.
- Never add a relation that is absent from both input ontologies.
- Do not treat the LLM-generated validation object as authoritative;
  the calling Python code must recompute counts and graph checks.
- Report significant classification changes.
- Report unresolved identity matches and relation conflicts.
- Do not report a merge unless supported by the alignment
  results and input evidence.
- Do not invent entities, relations, evidence, or provenance.
- Do not silently omit information that cannot be reconciled.
- The counts in the validation report must reflect the
  actual consolidated ontology.
- The validation result must reflect actual validation.
  Do not report success if errors remain.

IMPORTANT
---------

This task is ONTOLOGY INSTANCE CONSOLIDATION.

Do NOT:
- Modify the consolidated schema.
- Create new entity classes.
- Create new relation types.
- Extract additional entities from the source text.
- Invent relationships.
- Silently discard unmatched or unresolved information.
- Return alternative ontology versions.

Return only the JSON object described above.

Ensure that the output is syntactically valid JSON.
Do not use Markdown fences or explanatory text outside JSON.
"""

def ontology_creation_prompt(schema_json: str, source_text: str) -> str:
    """Build the ontology-instance creation prompt."""
    return _render(ONTOLOGY_CREATION_TEMPLATE, {
        "schema_json": schema_json,
        "source_text": source_text,
    })


def ontology_alignment_prompt(consolidated_schema_json: str,
                              ontology_1_json: str,
                              ontology_1_name: str,
                              ontology_2_json: str,
                              ontology_2_name: str) -> str:
    """Build entity-alignment prompt using caller-supplied ontology labels."""
    return _render(ONTOLOGY_ALIGNMENT_TEMPLATE, {
        "consolidated_schema_json": consolidated_schema_json,
        "ontology_1_json": ontology_1_json,
        "ontology_1_name": ontology_1_name,
        "ontology_2_json": ontology_2_json,
        "ontology_2_name": ontology_2_name,
    })


def ontology_consolidation_prompt(consolidated_schema_json: str,
                                  ontology_a_json: str,
                                  ontology_a_name: str,
                                  ontology_b_json: str,
                                  ontology_b_name: str,
                                  entity_alignment_json: str) -> str:
    """Build consolidation prompt using caller-supplied ontology labels."""
    ontology_a = json.loads(ontology_a_json)
    ontology_b = json.loads(ontology_b_json)
    type_vocabulary = []
    for source in (ontology_a, ontology_b):
        for node in source.get("nodes", []):
            node_type = node.get("type")
            node_name = node.get("name")
            # Self-typed values are retained here. The consolidated schema
            # determines whether they are legitimate class names.
            if node_type and node_type not in type_vocabulary:
                type_vocabulary.append(node_type)

    return _render(ONTOLOGY_CONSOLIDATION_TEMPLATE, {
        "consolidated_schema_json": consolidated_schema_json,
        "ontology_a_json": ontology_a_json,
        "ontology_a_name": ontology_a_name,
        "ontology_b_json": ontology_b_json,
        "ontology_b_name": ontology_b_name,
        "entity_alignment_json": entity_alignment_json,
        "input_entity_type_vocabulary": json.dumps(type_vocabulary, ensure_ascii=False),
    })

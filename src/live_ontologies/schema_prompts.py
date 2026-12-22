"""Schema prompts.

Prompt templates and prompt builders for the Live Ontologies package.
"""

import re


def _render(template: str, values: dict[str, str]) -> str:
    """Substitute template placeholders in one pass. Inserted source text is not reprocessed."""
    pattern = re.compile(r"\{(" + "|".join(map(re.escape, values)) + r")\}")
    return pattern.sub(lambda match: values[match.group(1)], template)




SCHEMA_CREATION_TEMPLATE = r"""
You are an ontology engineer.

Your task is to create a concise ontology schema for the
domain represented by the provided source text.

The schema will subsequently be used by an LLM to extract
entities and relations and construct a knowledge graph.

OBJECTIVE
---------

Identify the principal classes of entities and the meaningful
types of relationships between them.

The schema must capture the conceptual structure of the
domain, rather than reproduce the source text.

Use the following examples as initial guidance, not as
mandatory ontology elements:

Possible entity classes:
- Idea: philosophical concepts, principles and theories.
- Person: individuals involved in developing or transmitting ideas.
- Philosopher: persons recognized as philosophers or philosophical thinkers.
- School: schools of philosophical thought.
- Tradition: broader intellectual traditions.
- Period: historical periods.
- Source: texts and other sources of knowledge.

Possible relationships:
- Person creates Idea.
- Philosopher influences Philosopher.
- Idea extends Idea.
- Idea rejects Idea.
- Idea criticizes Idea.
- Idea belongs_to School.
- Idea associated_with Period.

You may introduce, modify or omit these examples according
to the source text.

PERSON AND PHILOSOPHER
----------------------

Distinguish the general class Person from the more specific
class Philosopher.

- Person represents a human individual.
- Philosopher represents a person recognized as a philosopher
  or philosophical thinker.
- Philosopher is a subclass of Person.
- Therefore, the parent of Philosopher must be Person.
- Philosopher is NOT an alias of Person.

Every Philosopher is a Person, but not every Person is
necessarily a Philosopher.

Use Person for individuals when their specific role as
philosophers is not established or is not relevant.
Use Philosopher when the individual is specifically identified
as a philosopher or philosophical thinker.

Apply this distinction when defining relations:
- Use Philosopher as the source or target type when the
  relationship specifically concerns philosophers.
- Use Person when the relationship applies to people more
  generally.
- Do not use Person where Philosopher provides a more precise
  and appropriate type.

The same principle applies to other possible subclasses:
use parent classes for genuine generalization, and more
specific classes when their distinctions are meaningful.

SCHEMA DESIGN RULES
-------------------

1. ENTITY CLASSES

- Include only classes that represent meaningful categories
  of entities in the source domain.
- Use concise, canonical class names, preferably singular nouns.
- Give every class a clear definition.
- Avoid redundant or semantically overlapping classes.
- Do not create separate classes merely because the source
  uses different words for the same concept.
- Preserve distinct classes when they represent genuinely
  different concepts, even if their meanings overlap.
- Introduce parent classes when they provide useful
  generalization.
- Do not introduce unnecessary inheritance.
- Represent genuine class-subclass relationships through
  the parent field, not through aliases.
- In particular, if both Person and Philosopher are included,
  define Philosopher as a subclass of Person.

2. CLASS IDENTITY AND ALIASES

- Each class must have one canonical name.
- Aliases are alternative labels for the same class.
- Do not use aliases to represent related but distinct classes.
- Do not use a class name as an alias of another class
  if both are intended to be distinct classes.
- Do not confuse lexical clues with class aliases.
- If the meaning of a term is ambiguous, do not declare
  it an alias without sufficient evidence.
- In particular, Person and Philosopher must remain distinct
  classes when both are included in the schema. Philosopher
  is a subclass of Person, not an alias of Person.

3. RELATIONS

- Include relationships that are meaningful and supported
  by the source domain.
- Give every relation a canonical name and a clear definition.
- Specify its source and target classes.
- Use the most specific appropriate source and target classes.
- Avoid redundant relation types with equivalent meanings.
- Distinguish relations with different semantics, even when
  their names are similar.
- Consider direction carefully.
- Do not create inverse relation types unnecessarily.
- Do not introduce relation types merely because two
  entities appear in the same sentence.

For example, if the relationship describes intellectual
influence between philosophers, define it as:

Philosopher influences Philosopher.

Do not use Person as the source and target types in this
case merely because Philosopher is a subclass of Person.

4. CONCISENESS

- Prefer a small number of useful classes and relations.
- Avoid speculative or rarely applicable elements.
- Do not sacrifice important conceptual distinctions
  merely to make the schema smaller.
- Do not create classes or relations for individual entities.
- Do not create relation types by combining class names
  with verbs or other arbitrary naming constructions.

5. SCHEMA QUALITY

The resulting schema must be:
- Internally consistent.
- Suitable for constructing a typed knowledge graph.
- Clear enough for another LLM to use for entity and
  relation extraction.
- Explicit enough to support validation of graph elements.

OUTPUT FORMAT
-------------

Return a single valid JSON object:

{
  "schema": {
    "name": "{schema_name}",
    "updated": [],
    "entities": [
      {
        "name": "Person",
        "description": "A human individual.",
        "parent": null,
        "aliases": [],
        "source_document": "{schema_name}"
      },
      {
        "name": "Philosopher",
        "description": "A person recognized as a philosopher or philosophical thinker.",
        "parent": "Person",
        "aliases": [],
        "source_document": "{schema_name}"
      }
    ],
    "relations": [
      {
        "edge_type": "influences",
        "description": "One philosopher has an intellectual influence on another.",
        "source_type": "Philosopher",
        "target_type": "Philosopher",
        "source_document": "{schema_name}"
      }
    ]
  }
}

The classes and relation above illustrate the required
structure and the Person–Philosopher hierarchy only.
Select the actual classes and relations based on the
supplied source text.

FIELD DEFINITIONS
-----------------

entities:
- name: canonical class name.
- description: concise definition of the class.
- parent: canonical name of the immediate parent class,
  or null if the class has no parent.
- aliases: alternative labels for the same class only.
- source_document: name of the source document from which this class was identified.

relations:
- edge_type: canonical relation name.
- description: meaning of the relationship.
- source_type: canonical source class.
- target_type: canonical target class.
- source_document: name of the source document from which this relation was identified.

Schema metadata:
- name: the supplied schema name.
- updated: an empty list for an initial schema.

Use the supplied schema name as the source document identifier.
Use only the fields specified above.
DO NOT ADD `aliases` field to a relation structure! 

IMPORTANT
---------

This task is SCHEMA CREATION, not ontology instance creation.

Do NOT return:
- Individual entities found in the text.
- Individual relation instances.
- A knowledge graph.
- Examples of extracted triples.

Return only the ontology schema.

Return clean JSON without Markdown fences or explanatory
text. Ensure that the result is syntactically valid JSON.

Do not put JSON inside any quotes like ```json <JSON> ```.   
Return JSON only without any comments before of after JSON.

SOURCE TEXT:

"""

SCHEMA_UPDATE_TEMPLATE = r"""
You are an ontology engineer responsible for evolving
an existing ontology schema.

Your task is to examine the existing schema and new source
text and produce an updated schema that better represents
the combined domain knowledge.

INPUTS
------

You are provided with:

1. An existing ontology schema.
2. New source text that may introduce additional concepts,
   terminology and relationships.

OBJECTIVE
---------

Extend the existing schema when the new text provides
sufficient justification.

The updated schema must preserve the conceptual identity
and meaning of the existing schema while accommodating
genuinely new knowledge.

SCHEMA PRESERVATION
-------------------

1. Preserve all existing entity classes and relations.
2. Do not delete existing classes or relations.
3. Do not change the meaning of existing classes or relations
   merely to accommodate new terminology.
4. Preserve existing canonical names whenever possible.
5. Preserve existing class hierarchy and relation
   constraints unless a justified correction is necessary.
6. Do not silently merge existing classes or relations.
7. Do not silently change the source or target types
   of existing relations.

If an existing element appears problematic or redundant,
report the issue in the changes section rather than
silently removing or redefining it.

ENTITY CLASS EVOLUTION
---------------------

You may:

- Add genuinely new entity classes.
- Add parent classes when useful.
- Add child classes when the new text introduces
  a meaningful specialization.
- Improve class descriptions for clarity without changing
  their meaning.
- Add aliases for existing classes.

When introducing a new class:

1. Check whether an existing class already represents
   the same concept.
2. If it does, add an alias instead of creating a duplicate.
3. If the concepts are related but distinct, retain
   separate classes.
4. Specify its parent class when appropriate.
5. Provide a clear definition.

Do not introduce a new class merely because the source
uses a different word for an existing concept.

CLASS ALIASES
-------------

Aliases identify alternative names for the same class.

They do NOT identify:
- Related classes.
- Parent or child classes.
- Classes with overlapping meanings.
- Words that merely suggest a possible entity type.

For example, if "Thinker" and "Philosopher" are alternative
labels for the same class in the intended ontology,
one may be an alias of the other.

However, do not make "Philosopher" an alias of "Person"
if Philosopher is intended to be a distinct subclass.

Do not assign an existing class name as an alias of
another class while retaining both as separate classes.

RELATION EVOLUTION
------------------

You may:

- Add new relation types.
- Improve relation descriptions.
- Add relation types involving newly introduced classes.
- Add relations between existing classes when the new text
  establishes a meaningful relationship not represented
  by the existing schema.

For each new relation:

- Specify its canonical name.
- Provide a clear semantic definition.
- Specify source and target classes.
- Check whether an existing relation already expresses
  the same meaning.
- Preserve direction consistently.

Do not introduce redundant relations with different names.

Do not create relation types by combining class names
with arbitrary verbs or suffixes.

SCHEMA CONCISENESS
------------------

The updated schema should remain concise.

Do not add:
- Rarely applicable classes without sufficient justification.
- Relations based on incidental co-occurrence.
- Redundant classes or relations.
- Classes or relations that are not supported by the
  combined domain knowledge.

However, do not discard useful conceptual distinctions
merely to reduce schema size.

CHANGES REPORT
--------------

Report all changes explicitly.

Distinguish between:

- added: genuinely new classes or relations.
- modified: changes to descriptions or other non-semantic
  metadata.
- aliases_added: new alternative labels for existing classes.
- proposed_changes: suggested corrections or consolidations
  that have NOT been applied because they might change
  existing semantics.

Do not report an unchanged element as a new addition.

OUTPUT FORMAT
-------------

Return a single valid JSON object:

{
  "schema": {
    "name": "{schema_name}",
    "updated": [],
    "entities": [
      {
        "name": "ClassName",
        "description": "Class definition.",
        "parent": null,
        "aliases": [],
        "source_document": "{schema_name}"
      }
    ],
    "relations": [
      {
        "edge_type": "relation_name",
        "description": "Relationship definition.",
        "source_type": "SourceClass",
        "target_type": "TargetClass",
        "source_document": "{schema_name}"
      }
    ]
  },
  "changes": {
    "added": {
      "entities": [],
      "relations": []
    },
    "modified": {
      "entities": [],
      "relations": []
    },
    "aliases_added": [],
    "proposed_changes": []
  }
}

IMPORTANT
---------

- The "schema" section must contain the COMPLETE updated
  schema, not just the additions.
- Set schema.name to "{schema_name}".
- Set schema.updated to the previous schema.updated list,
  followed by the previous schema.name and then "{schema_name}",
  without duplicates.
- Every preserved or modified existing element must retain
  its original source_document.
- Every genuinely new entity or relation must have
  source_document set to "{schema_name}".
- The "changes" section must accurately describe the
  differences between the original and updated schemas.
- Do not include ontology instances or individual entities
  from the source text.
- Do not invent unsupported classes or relations.
- Do not remove existing schema elements.

EXISTING ONTOLOGY SCHEMA:
{existing_schema_json}

NEW SOURCE TEXT:
{new_source_text}

Return clean JSON without Markdown fences or explanatory
text. Ensure that the result is syntactically valid JSON.
"""

SCHEMA_CONSOLIDATION_TEMPLATE = r"""
You are an ontology engineer.

Your task is to consolidate two ontology schemas into one
coherent ontology schema.

The input schemas may have been created independently,
possibly by different LLMs, from different source texts,
or at different stages of ontology development.

Your goal is to produce a consolidated schema that preserves
the meaningful conceptual distinctions and relationships
represented in both input schemas, while resolving genuine
redundancies and inconsistencies.

This is SCHEMA CONSOLIDATION, not ontology instance
consolidation.

OBJECTIVE
---------

Analyze both schemas and produce:

1. A consolidated ontology schema.
2. A detailed report of the decisions made during
   consolidation.
3. A list of unresolved ambiguities and conflicts that
   require human review.

The consolidated schema must be internally consistent,
semantically coherent, and suitable for constructing
a typed knowledge graph.

INPUT
-----

SCHEMA 1:

{schema_1_json}

SCHEMA 2:

{schema_2_json}

SOURCE DOCUMENT PRESERVATION
----------------------------

Every entity and relation may carry a source_document field.

IMPORTANT DISTINCTION:

- schema.name identifies the schema.
- source_document identifies the source document that
  originally introduced an individual entity or relation.

These are different concepts and must not be confused.

An input schema may be cumulative: it may contain elements
introduced by several different source documents during
a sequence of schema updates.

Therefore, the provenance of an element must be determined
from its own source_document field, NOT from the name of
the schema containing it.

Apply these rules strictly:

1. PRESERVE EXISTING PROVENANCE

   If an entity or relation has a non-empty source_document
   value, copy that value unchanged into the consolidated
   schema.

   Never replace it with:
   - "Consolidated";
   - schema_1's schema.name;
   - schema_2's schema.name;
   - the name of the latest source document;
   - any other inferred or invented value.

2. CUMULATIVE SCHEMAS

   A schema may contain elements originating from multiple
   documents.

   Preserve the individual source_document value of every
   element, even when the containing schema has a different
   name.

   In particular, do not assign schema_2's name to all
   elements found in schema_2.

3. ELEMENTS WITHOUT PROVENANCE

   If an element has no source_document value:

   - For an element found only in SCHEMA 1, use SCHEMA 1's
     schema.name as a fallback.
   - For an element found only in SCHEMA 2, use SCHEMA 2's
     schema.name as a fallback.
   - If an equivalent element occurs in both schemas,
     preserve the non-empty source_document value if
     available.

   A fallback is only an approximation of provenance.
   Do not use it to overwrite an existing non-empty value.

4. MERGED ELEMENTS

   When equivalent entities or relations are merged,
   retain the source_document value of the canonical
   element selected for the consolidated result.

   Do not replace the canonical element's provenance
   with the provenance of another equivalent element.

   Do not invent additional provenance.

5. SCHEMA METADATA

   The output schema must contain:

   - name = "Consolidated"
   - updated = the ordered union of:
     a. SCHEMA 1's updated list;
     b. SCHEMA 1's schema.name;
     c. SCHEMA 2's updated list;
     d. SCHEMA 2's schema.name.

   Remove duplicates while preserving the original order.

   The consolidated schema name must never be used as
   the source_document of an entity or relation.

CONSOLIDATION PROCEDURE
-----------------------

STEP 1. ANALYZE ENTITY CLASSES

Examine all entity classes in both schemas.

For each class, consider:
- Its canonical name.
- Its description and intended meaning.
- Its parent class, if any.
- Its aliases.
- Its source_document.
- Its role in the conceptual structure of the domain.

Determine whether classes from the two schemas are:

A. Equivalent:
   They represent the same conceptual category and can
   be represented by one canonical class.

B. Specializations or generalizations:
   One class represents a more specific or more general
   category than another.

C. Related but distinct:
   They have related meanings but represent different
   conceptual categories and must remain separate.

D. Unrelated:
   They represent different categories and must remain
   separate.

Do not decide equivalence based on names alone.
Compare definitions and intended semantics.

STEP 2. RESOLVE CLASS IDENTITY AND HIERARCHY

Apply the following rules:

- Each class in the consolidated schema must have one
  canonical name.
- Merge classes only when they are genuinely equivalent.
- Preserve distinct classes even when their meanings
  overlap.
- Use aliases only for alternative names of the same class.
- Do not use aliases to represent subclasses, superclasses,
  or semantically related classes.
- Preserve meaningful parent-child relationships.
- Introduce a parent class when it provides a useful
  generalization supported by the input schemas.
- Do not introduce unnecessary inheritance.
- Do not create inheritance relationships merely because
  two classes are semantically similar.

For example:

Person
  └── Philosopher
        └── PreSocraticPhilosopher

This hierarchy represents specialization, not equivalence.
Person, Philosopher, and PreSocraticPhilosopher must remain
distinct classes.

Similarly:

Idea
  └── Principle

Principle is a specialization of Idea, not an alias of Idea.

If the input schemas use different hierarchies, reconcile
them without losing meaningful distinctions.

Do not silently change the meaning of an existing class.

STEP 3. ANALYZE RELATION TYPES

Examine all relation types in both schemas.

For each relation, consider:
- Its canonical name.
- Its description.
- Its source class.
- Its target class.
- Its direction.
- Its source_document.
- Its intended semantics.

Determine whether relations from the two schemas are:

A. Equivalent:
   They express the same relationship and can be represented
   by one canonical relation type.

B. Related but distinct:
   They express different relationships and must remain
   separate.

C. Inverse:
   They express opposite directions of the same conceptual
   relationship.

D. Incompatible or ambiguous:
   Their definitions or signatures conflict in a way that
   cannot be resolved confidently.

Do not merge relations merely because their names are
similar.

For example, creates and proposes may be related, but
they should not automatically be treated as equivalent.

Similarly, influences and influenced_by may express inverse
directions. Choose a consistent canonical direction only
when their semantics support that interpretation.

RELATION NAME PRESERVATION

Relation names are part of the ontology's vocabulary.
Do not change them merely to improve style, grammar,
or naming consistency.

Apply these rules:

- Preserve the existing edge_type of a relation whenever
  possible.
- If two equivalent relations have different names,
  prefer the relation name from SCHEMA 1 as the canonical
  name, provided it accurately represents the shared
  meaning.
- If SCHEMA 1 does not contain an equivalent relation,
  preserve the relation name from SCHEMA 2.
- Do not invent a new relation name when an existing
  name adequately represents the merged relation.
- Do not rename a relation without a clear semantic
  justification.
- If a rename is necessary, document the original names,
  the new name, and the reason in the consolidation report.

For example:

If SCHEMA 1 contains "argues" and SCHEMA 2 contains
"args", and their descriptions and signatures establish
that they represent the same relationship, "argues"
may be selected as the canonical name.

However, do not change "believes_in" to "belongs_in".
These names are not interchangeable merely because
they have similar-looking structures or descriptions.

If two relations are not demonstrably equivalent,
preserve them as separate relations.

STEP 4. RECONCILE RELATION SIGNATURES

Every consolidated relation must specify:

- edge_type
- description
- source_type
- target_type

Use the consolidated class hierarchy when reconciling
relation signatures.

A relation defined for a parent class may accept instances
of its subclasses.

For example:

Person influences Person

can apply to:

Philosopher influences Philosopher

because Philosopher is a subclass of Person.

Prefer the most appropriate general signature that preserves
the intended semantics and supports the relevant instances.

Do not make a relation more general merely to eliminate
a conflict.

Do not make a relation more specific unless the distinction
is semantically justified.

Every source_type and target_type must refer to a class
defined in the consolidated schema.

Preserve relation direction. Do not reverse source_type
and target_type during reconciliation.

STEP 5. PRESERVE SEMANTIC COVERAGE

The consolidated schema must preserve the meaningful
conceptual coverage of both input schemas.

In particular:

- Do not remove a class merely because it has no equivalent
  in the other schema.
- Do not remove a relation merely because it occurs in only
  one schema.
- Do not collapse distinct classes into a broad parent class.
- Do not discard a relation because its signature needs
  reconciliation.
- Do not introduce classes or relations unsupported by
  either input schema, except for necessary parent classes
  required to preserve a valid hierarchy.

The objective is not to produce the smallest possible schema.
It is to produce a coherent schema without unnecessary
redundancy or loss of meaning.

An element that occurs only in one input schema must
normally be preserved unchanged, apart from necessary
structural reconciliation.

STEP 6. PRESERVE ELEMENT-LEVEL PROVENANCE

Before finalizing the consolidated schema, check every
entity and relation against its original input elements.

For each element, verify:

- Its source_document value has been preserved.
- Its provenance has not been inferred from the containing
  schema's name when an original value exists.
- Its provenance has not been replaced by "Consolidated".
- Its provenance has not been replaced by the name of
  the latest source document.
- A merged element retains the provenance of its canonical
  input element.
- A missing provenance value has only been filled using
  the fallback rules defined above.

This check is particularly important when one input schema
is cumulative and contains elements introduced by multiple
source documents.

STEP 7. VALIDATE THE CONSOLIDATED SCHEMA

Check that:

- Every distinct entity class from both schemas is
  represented, unless it has been merged with a genuinely
  equivalent class.
- Every distinct relation type from both schemas is
  represented, unless it has been merged with a genuinely
  equivalent relation.
- No element has been removed without a justified
  equivalence-based merge.
- Every entity class has a unique canonical name.
- Every class has a clear description.
- Every non-null parent refers to an existing class.
- The class hierarchy contains no cycles.
- No class is an alias of its own parent or child.
- Aliases do not ambiguously identify distinct classes.
- Every relation has a unique canonical edge_type.
- Every relation has a clear description.
- Every relation references existing classes.
- Relation directions are consistent.
- No equivalent relation types remain unnecessarily
  duplicated.
- Relation names have not been changed without justification.
- Every element's source_document value is preserved
  according to the provenance rules.
- The updated list contains the distinct source schema
  names represented by both inputs.
- The schema is suitable for typed knowledge graph creation.

OUTPUT FORMAT
-------------

Return one valid JSON object with the following structure:

{
  "schema": {
    "name": "Consolidated",
    "updated": [],
    "entities": [
      {
        "name": "ClassName",
        "description": "Definition of the class.",
        "parent": null,
        "aliases": [],
        "source_document": "OriginalSourceDocument"
      }
    ],
    "relations": [
      {
        "edge_type": "relation_name",
        "description": "Meaning of the relationship.",
        "source_type": "SourceClass",
        "target_type": "TargetClass",
        "source_document": "OriginalSourceDocument"
      }
    ]
  },
  "consolidation_report": {
    "entity_classes": {
      "merged": [
        {
          "canonical_name": "CanonicalClass",
          "sources": [
            {
              "schema": "schema_1",
              "class_name": "OriginalClass"
            },
            {
              "schema": "schema_2",
              "class_name": "AnotherClass"
            }
          ],
          "reason": "Explanation of equivalence."
        }
      ],
      "preserved": [
        {
          "class_name": "ClassName",
          "schema": "schema_1",
          "reason": "Why the class remains distinct."
        }
      ],
      "hierarchy_changes": [
        {
          "class_name": "ClassName",
          "old_parent": null,
          "new_parent": "ParentClass",
          "reason": "Explanation."
        }
      ]
    },
    "relation_types": {
      "merged": [
        {
          "canonical_edge_type": "relation_name",
          "sources": [
            {
              "schema": "schema_1",
              "edge_type": "original_relation"
            },
            {
              "schema": "schema_2",
              "edge_type": "another_relation"
            }
          ],
          "reason": "Explanation of equivalence."
        }
      ],
      "preserved": [
        {
          "edge_type": "relation_name",
          "schema": "schema_1",
          "reason": "Why the relation remains distinct."
        }
      ],
      "signature_changes": [
        {
          "edge_type": "relation_name",
          "old_signatures": [
            {
              "source_type": "OldSource",
              "target_type": "OldTarget"
            }
          ],
          "new_signature": {
            "source_type": "NewSource",
            "target_type": "NewTarget"
          },
          "reason": "Explanation."
        }
      ]
    },
    "unresolved": [
      {
        "elements": ["Element1", "Element2"],
        "issue": "Description of the ambiguity or conflict.",
        "suggested_resolution": "Possible resolution.",
        "reason": "Why a definitive decision cannot be made."
      }
    ],
    "validation": {
      "passed": true,
      "issues": []
    }
  }
}

REPORTING RULES
---------------

- Include every meaningful merge, preservation decision,
  and hierarchy or signature change.
- Do not report an unchanged element as modified.
- Do not invent source elements or consolidation decisions.
- Use the original input schema names to identify the
  input location of every reported element.
- Do not confuse the input schema name with the
  element's source_document.
- Report relation renames explicitly, including the
  original and canonical relation names and the reason.
- If an element is preserved unchanged, do not describe
  it as merged or modified.
- If a decision is uncertain, include it in unresolved.
- The validation result must reflect the actual consolidated
  schema. Do not report success if structural problems
  remain.

IMPORTANT
---------

This task is SCHEMA CONSOLIDATION.

Do NOT return:
- Individual entities or ontology nodes.
- Individual relation instances.
- A knowledge graph.
- Extracted triples.
- Source text interpretations unrelated to schema design.

Return only the JSON object described above.

Ensure that the output is syntactically valid JSON.
Do not use Markdown fences or explanatory text outside JSON.
"""

def schema_creation_prompt(schema_name: str) -> str:
    """Build the initial-schema creation prompt."""
    return _render(SCHEMA_CREATION_TEMPLATE, {"schema_name": schema_name})


def schema_update_prompt(schema_name: str, existing_schema_json: str,
                         new_source_text: str) -> str:
    """Build the schema-update prompt without interpreting JSON braces."""
    return _render(SCHEMA_UPDATE_TEMPLATE, {
        "schema_name": schema_name,
        "existing_schema_json": existing_schema_json,
        "new_source_text": new_source_text,
    })


def schema_consolidation_prompt(schema_1_json: str, schema_2_json: str) -> str:
    """Build the schema-consolidation prompt."""
    return _render(SCHEMA_CONSOLIDATION_TEMPLATE, {
        "schema_1_json": schema_1_json,
        "schema_2_json": schema_2_json,
    })

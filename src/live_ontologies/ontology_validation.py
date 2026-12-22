"""Deterministic repair and validation for ontology-instance consolidation.

The LLM proposes canonical node descriptions and identity decisions. This
module enforces graph integrity from the two source ontologies, alignment,
and consolidated schema. It does not ask an LLM to validate its own output.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata
from collections import defaultdict
from typing import Any


def _load(value: str | dict) -> dict:
    return json.loads(value) if isinstance(value, str) else copy.deepcopy(value)


def _ontology(data: dict) -> dict:
    return data.get("ontology", data)


def _schema(data: dict) -> dict:
    return data.get("schema", data)


def _sources(value: Any) -> list:
    if not value:
        return []
    values = value if isinstance(value, list) else [value]
    result = []
    for item in values:
        if item and item not in result:
            result.append(item)
    return result


def _records(value: Any) -> list[dict]:
    if not value:
        return []
    if isinstance(value, list):
        return [copy.deepcopy(x) for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        return [copy.deepcopy(value)]
    return [{"text": str(value)}]


def _origin_values(value: Any) -> list[str]:
    if not value:
        return []
    values = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(str(x) for x in values if x))


def _set_origins(record: dict, field: str, origins: list[str]) -> None:
    origins = list(dict.fromkeys(x for x in origins if x))
    if origins:
        record[field] = origins[0] if len(origins) == 1 else origins
    else:
        record.pop(field, None)


def _merge_attributed_records(records: list[dict], origin_field: str,
                              fallback_origin: str | None = None,
                              evidence_records: bool = False) -> list[dict]:
    merged: dict[str, dict] = {}
    for original in records:
        item = copy.deepcopy(original)
        origins = _origin_values(item.get(origin_field))
        if evidence_records:
            legacy_source = item.pop("source", None)
            if legacy_source and not origins:
                origins = _origin_values(legacy_source)
        if not origins and fallback_origin:
            origins = [fallback_origin]
        content = {k: v for k, v in item.items() if k != origin_field}
        key = json.dumps(content, ensure_ascii=False, sort_keys=True, default=str)
        if key not in merged:
            merged[key] = item
            merged[key]["__origins__"] = []
        merged[key]["__origins__"].extend(origins)
    result = []
    for item in merged.values():
        origins = item.pop("__origins__", [])
        _set_origins(item, origin_field, origins)
        result.append(item)
    return result


def _merge_description_records(target: dict, source: dict, source_label: str) -> None:
    records = _records(source.get("descriptions"))
    if not records and source.get("description"):
        records = [{"text": source["description"]}]
    for record in records:
        if record.get("text") and not record.get("source_ontology"):
            record["source_ontology"] = source_label
    target["descriptions"] = _merge_attributed_records(
        _records(target.get("descriptions")) + records, "source_ontology"
    )


def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "_", value).strip("_").lower()
    return value or "entity"


def _schema_maps(schema_json: str | dict):
    schema = _schema(_load(schema_json))
    entities = {x["name"]: x for x in schema.get("entities", []) if x.get("name")}
    relations = {x["edge_type"]: x for x in schema.get("relations", []) if x.get("edge_type")}
    parent = {name: item.get("parent") for name, item in entities.items()}
    return schema, entities, relations, parent


def _is_subclass(actual: str, expected: str, parent: dict[str, str | None]) -> bool:
    if actual == expected:
        return True
    seen = set()
    current = actual
    while current and current not in seen:
        seen.add(current)
        current = parent.get(current)
        if current == expected:
            return True
    return False


def _most_specific(types: list[str], parent: dict[str, str | None]) -> str | None:
    types = list(dict.fromkeys(t for t in types if t))
    if not types:
        return None
    # A type is more specific when it is a descendant of another candidate.
    leaves = [t for t in types if not any(t != other and _is_subclass(other, t, parent) for other in types)]
    return leaves[0] if leaves else types[0]


def _node_key(label: str, name: str) -> tuple[str, str]:
    return str(label), str(name)


def _alignment_map(alignment_json: str | dict, source_labels: list[str]):
    alignment_data = _load(alignment_json)
    alignment = alignment_data.get("alignment", alignment_data)
    mapping: dict[tuple[str, str], str] = {}
    match_groups = []
    for group in alignment.get("matches", []):
        canonical = group.get("canonical_entity") or {}
        canonical_name = canonical.get("name")
        entities = group.get("entities", [])
        if not canonical_name:
            names = [x.get("name") for x in entities if x.get("name")]
            canonical_name = names[0] if names else None
        if not canonical_name:
            continue
        match_groups.append((canonical_name, entities, group))
        for item in entities:
            label = item.get("ontology")
            name = item.get("name")
            if label and name:
                mapping[_node_key(label, name)] = canonical_name
    return alignment, mapping, match_groups


def _resolve_name(label: str, name: str, mapping: dict, aliases: dict) -> str:
    return mapping.get(_node_key(label, name), aliases.get((label, name), name))


def _merge_list_field(target: dict, source: dict, field: str, source_label: str,
                      text_field: str | None = None):
    current = _records(target.get(field))
    incoming = _records(source.get(field))
    if field == "evidence":
        # Evidence is rebuilt only from source evidence fields, never from descriptions.
        for item in incoming:
            if "text" in item and not item.get("source_ontology") and not item.get("source"):
                item["source_ontology"] = source_label
        target[field] = _merge_attributed_records(
            current + incoming, "source_ontology",
            fallback_origin=source_label, evidence_records=True
        )
    elif field == "provenance":
        if not incoming:
            incoming = [{"ontology": source_label,
                         "original_name": source.get("name")}]
        target[field] = _merge_attributed_records(
            current + incoming, "ontology", fallback_origin=source_label
        )
    elif field == "schema_source":
        values = _sources(target.get(field)) + _sources(source.get(field, source.get("source_document")))
        target[field] = list(dict.fromkeys(values))


def _select_node_type(source_nodes: list[tuple[str, dict]], schema_entities: dict,
                      parent: dict, proposed: dict | None = None) -> str | None:
    allowed = []
    for _, node in source_nodes:
        t = node.get("type")
        # Self-typed nodes are valid when the class is declared in the schema.
        if t in schema_entities:
            allowed.append(t)
    proposed_type = (proposed or {}).get("type")
    most_specific = _most_specific(allowed, parent)
    # Do not let a broad LLM-proposed class override a more specific class
    # already assigned to one of the contributing input nodes.
    if proposed_type in allowed and not any(
        proposed_type != candidate and _is_subclass(candidate, proposed_type, parent)
        for candidate in allowed
    ):
        return proposed_type
    return most_specific


def _validate_graph(nodes: list[dict], relations: list[dict], schema_entities: dict,
                    schema_relations: dict, parent: dict) -> dict:
    by_name = {n.get("name"): n for n in nodes}
    ids = [n.get("canonical_id") for n in nodes]
    duplicate_ids = sorted({x for x in ids if x and ids.count(x) > 1})
    missing_endpoints, invalid_node_types, invalid_relation_types = [], [], []
    endpoint_type_mismatches, signature_violations, duplicate_relations = [], [], []
    seen_relations = set()
    for node in nodes:
        if node.get("type") not in schema_entities:
            invalid_node_types.append({"name": node.get("name"), "type": node.get("type")})
    for rel in relations:
        sname, tname = rel.get("source_name"), rel.get("target_name")
        source, target = by_name.get(sname), by_name.get(tname)
        if source is None or target is None:
            missing_endpoints.append({"type": rel.get("type"), "source_name": sname,
                                      "target_name": tname,
                                      "missing": [x for x, n in ((sname, source), (tname, target)) if n is None]})
        if source and rel.get("source_type") != source.get("type"):
            endpoint_type_mismatches.append({"relation": rel.get("type"), "endpoint": "source",
                                             "name": sname, "recorded": rel.get("source_type"),
                                             "actual": source.get("type")})
        if target and rel.get("target_type") != target.get("type"):
            endpoint_type_mismatches.append({"relation": rel.get("type"), "endpoint": "target",
                                             "name": tname, "recorded": rel.get("target_type"),
                                             "actual": target.get("type")})
        rtype = rel.get("type")
        spec = schema_relations.get(rtype)
        if not spec:
            invalid_relation_types.append({"type": rtype, "source_name": sname, "target_name": tname})
        elif source and target:
            expected_s, expected_t = spec.get("source_type"), spec.get("target_type")
            if (expected_s and not _is_subclass(source.get("type"), expected_s, parent)) or \
               (expected_t and not _is_subclass(target.get("type"), expected_t, parent)):
                signature_violations.append({"type": rtype, "source": {"name": sname, "actual": source.get("type"), "expected": expected_s},
                                             "target": {"name": tname, "actual": target.get("type"), "expected": expected_t}})
        key = (rtype, sname, tname)
        if key in seen_relations:
            duplicate_relations.append({"type": rtype, "source_name": sname, "target_name": tname})
        seen_relations.add(key)
    issues = []
    for label, values in (("duplicate_canonical_ids", duplicate_ids),
                          ("missing_endpoints", missing_endpoints),
                          ("invalid_node_types", invalid_node_types),
                          ("invalid_relation_types", invalid_relation_types),
                          ("endpoint_type_mismatches", endpoint_type_mismatches),
                          ("schema_signature_violations", signature_violations),
                          ("duplicate_relations", duplicate_relations)):
        if values:
            issues.append({"check": label, "count": len(values), "details": values})
    return {
        "passed": not issues,
        "node_count": len(nodes),
        "relation_count": len(relations),
        "duplicate_canonical_ids": duplicate_ids,
        "missing_endpoints": missing_endpoints,
        "invalid_node_types": invalid_node_types,
        "invalid_relation_types": invalid_relation_types,
        "endpoint_type_mismatches": endpoint_type_mismatches,
        "schema_signature_violations": signature_violations,
        "duplicate_relations": duplicate_relations,
        "issues": issues,
    }


def repair_and_validate_consolidated_ontology(
    llm_result_json: str,
    ontology_a_json: str,
    ontology_a_name: str,
    ontology_b_json: str,
    ontology_b_name: str,
    entity_alignment_json: str,
    consolidated_schema_json: str,
) -> str:
    """Repair LLM consolidation using source ontologies as the graph authority.

    - Keeps schema-declared self-typed classes.
    - Restores every input node, using alignment matches only for identity merges.
    - Rebuilds relations solely from input relations (no unsupported additions).
    - Canonicalizes endpoints and recomputes endpoint types.
    - Merges duplicate relations and reports every merge/preservation.
    - Computes validation counts and violations in Python.
    """
    llm_data = _load(llm_result_json)
    proposed_ontology = _ontology(llm_data)
    proposed_nodes = proposed_ontology.get("nodes", [])
    proposed_by_name = {n.get("name"): n for n in proposed_nodes if n.get("name")}
    schema, schema_entities, schema_relations, parent = _schema_maps(consolidated_schema_json)
    alignment, name_map, match_groups = _alignment_map(entity_alignment_json,
                                                        [ontology_a_name, ontology_b_name])
    source_specs = [(ontology_a_name, _ontology(_load(ontology_a_json))),
                    (ontology_b_name, _ontology(_load(ontology_b_json)))]

    # Map alternate labels used by the alignment artifact to the caller labels.
    label_aliases = {}
    for label, _ in source_specs:
        label_aliases[label] = label
    for group in alignment.get("matches", []) + alignment.get("distinct", []) + alignment.get("unresolved", []):
        for item in group.get("entities", []):
            label = item.get("ontology")
            if label and label not in label_aliases:
                # When the alignment uses Initial/Consolidated and the caller
                # names are different, source order is the only safe mapping.
                if label in ("Initial", "ontology_1", "1"):
                    label_aliases[label] = ontology_a_name
                elif label in ("Consolidated", "ontology_2", "2"):
                    label_aliases[label] = ontology_b_name
    normalized_map = {}
    for (label, name), canonical in name_map.items():
        normalized_map[_node_key(label_aliases.get(label, label), name)] = canonical

    # Preserve all input nodes, merging only explicit same_entity alignment groups.
    source_nodes_by_final = defaultdict(list)
    source_node_labels = defaultdict(list)
    for label, source in source_specs:
        for node in source.get("nodes", []):
            original_name = node.get("name")
            final_name = _resolve_name(label, original_name, normalized_map, {})
            source_nodes_by_final[final_name].append((label, node))
            source_node_labels[final_name].append((label, original_name))

    final_nodes = []
    final_name_to_node = {}
    for final_name, contributions in source_nodes_by_final.items():
        proposed = proposed_by_name.get(final_name)
        # If LLM used an alias or different canonical spelling, find by alias.
        if proposed is None:
            for candidate in proposed_nodes:
                if final_name in candidate.get("aliases", []):
                    proposed = candidate
                    break
        chosen_type = _select_node_type(contributions, schema_entities, parent, proposed)
        if chosen_type is None:
            # Keep a visible invalid node rather than silently dropping source data.
            chosen_type = contributions[0][1].get("type")
        node = copy.deepcopy(proposed) if proposed else copy.deepcopy(contributions[0][1])
        # The LLM proposal is not an evidence source. Rebuild evidence from
        # the contributing input ontologies below, avoiding double counting.
        node["descriptions"] = []
        node["evidence"] = []
        node["provenance"] = []
        node["name"] = final_name
        node["type"] = chosen_type
        node.setdefault("description", contributions[0][1].get("description", ""))
        node.setdefault("descriptions", [])
        aliases = []
        for label, source_node in contributions:
            for alias in source_node.get("aliases", []) or []:
                if alias and alias != final_name and alias not in aliases:
                    aliases.append(alias)
            if source_node.get("name") != final_name and source_node.get("name") not in aliases:
                aliases.append(source_node.get("name"))
            _merge_description_records(node, source_node, label)
            _merge_list_field(node, source_node, "evidence", label)
            _merge_list_field(node, source_node, "provenance", label)
            _merge_list_field(node, source_node, "schema_source", label)
        for alias in (proposed or {}).get("aliases", []) or []:
            if alias and alias != final_name and alias not in aliases:
                aliases.append(alias)
        node["aliases"] = aliases
        if not node.get("evidence"):
            node["evidence"] = []
        if not node.get("provenance"):
            node["provenance"] = [{"ontology": label, "original_name": original}
                                   for label, original in source_node_labels[final_name]]
        if not node.get("schema_source"):
            node["schema_source"] = []
        # Stable ID: retain a unique proposed ID; otherwise derive from final type/name.
        proposed_id = (proposed or {}).get("canonical_id")
        node["canonical_id"] = proposed_id or f"{_slug(chosen_type)}:{_slug(final_name)}"
        final_nodes.append(node)
        final_name_to_node[final_name] = node

    # Ensure IDs are unique and stable if the LLM duplicated one.
    used_ids = set()
    for node in final_nodes:
        base = node["canonical_id"]
        candidate, suffix = base, 2
        while candidate in used_ids:
            candidate = f"{base}:{suffix}"
            suffix += 1
        node["canonical_id"] = candidate
        used_ids.add(candidate)

    # Resolve source node names through explicit identity matches.
    relation_groups = defaultdict(list)
    invalid_input_relations = []
    for label, source in source_specs:
        for rel in source.get("relations", []):
            source_name = _resolve_name(label, rel.get("source_name"), normalized_map, {})
            target_name = _resolve_name(label, rel.get("target_name"), normalized_map, {})
            rtype = rel.get("type")
            if rtype not in schema_relations:
                invalid_input_relations.append({"ontology": label, "type": rtype,
                                                "source_name": rel.get("source_name"),
                                                "target_name": rel.get("target_name"),
                                                "reason": "Relation type is not declared in the consolidated schema."})
                continue
            # An input relation may only survive if both resolved nodes exist.
            if source_name not in final_name_to_node or target_name not in final_name_to_node:
                invalid_input_relations.append({"ontology": label, "type": rtype,
                                                "source_name": rel.get("source_name"),
                                                "target_name": rel.get("target_name"),
                                                "reason": "Relation endpoint could not be resolved to a consolidated node."})
                continue
            key = (rtype, source_name, target_name)
            relation_groups[key].append((label, rel))

    final_relations = []
    merged_relation_report, preserved_relation_report = [], []
    for (rtype, source_name, target_name), contributions in relation_groups.items():
        source_node, target_node = final_name_to_node[source_name], final_name_to_node[target_name]
        first_label, first_rel = contributions[0]
        relation = copy.deepcopy(first_rel)
        relation.update({"type": rtype,
                         "source_type": source_node["type"], "source_name": source_name,
                         "target_type": target_node["type"], "target_name": target_name})
        evidence_records, provenance_records, schema_sources = [], [], []
        for label, item in contributions:
            for ev in _records(item.get("evidence")):
                if "text" in ev and not ev.get("source_ontology") and not ev.get("source"):
                    ev["source_ontology"] = label
                evidence_records.append(ev)
            prov = _records(item.get("provenance")) or [{"ontology": label,
                                                           "original_relation": item.get("type"),
                                                           "source_name": item.get("source_name"),
                                                           "target_name": item.get("target_name")}]
            provenance_records.extend(prov)
            for origin in _sources(item.get("schema_source", item.get("source_document"))):
                if origin not in schema_sources:
                    schema_sources.append(origin)
        relation["evidence"] = _merge_attributed_records(
            evidence_records, "source_ontology", evidence_records=True
        )
        relation["provenance"] = _merge_attributed_records(
            provenance_records, "ontology"
        )
        relation["schema_source"] = schema_sources
        relation.pop("source_document", None)
        final_relations.append(relation)
        if len(contributions) > 1:
            merged_relation_report.append({
                "final_relation": rtype, "source": source_name, "target": target_name,
                "input_relations": [{"ontology": label, "relation_type": item.get("type"),
                                     "source_name": item.get("source_name"),
                                     "target_name": item.get("target_name")} for label, item in contributions],
                "reason": "Same relation type and direction connect the same canonical endpoints."
            })
        else:
            label, item = contributions[0]
            preserved_relation_report.append({"relation_type": rtype, "source": source_name,
                                              "target": target_name, "ontology": label,
                                              "reason": "Preserved from an input ontology; no duplicate input relation."})

    # Complete entity merge/preservation accounting directly from alignment and inputs.
    merged_entity_report, preserved_entity_report = [], []
    for final_name, contributions in source_nodes_by_final.items():
        node = final_name_to_node[final_name]
        records = [{"ontology": label, "type": item.get("type"), "name": item.get("name")}
                   for label, item in contributions]
        if len(contributions) > 1:
            merged_entity_report.append({"canonical_id": node["canonical_id"],
                                         "input_entities": records,
                                         "final_type": node.get("type"),
                                         "reason": "Explicit same_entity alignment group."})
        else:
            preserved_entity_report.append({"canonical_id": node["canonical_id"],
                                            "name": final_name,
                                            "ontology": contributions[0][0],
                                            "reason": "No same_entity alignment decision merges this input node."})

    # Audit relation proposals made by the LLM. A proposal is accepted only
    # when the same typed, directed edge is derivable from the input graphs.
    alias_to_final = {}
    for node in final_nodes:
        for alias in node.get("aliases", []) or []:
            alias_to_final.setdefault(alias, node["name"])
    accepted_relation_keys = set(relation_groups)
    final_relation_by_key = {
        (rel.get("type"), rel.get("source_name"), rel.get("target_name")): rel
        for rel in final_relations
    }
    rejected_llm_relations = []
    for proposed_rel in proposed_ontology.get("relations", []):
        ptype = proposed_rel.get("type")
        psource = alias_to_final.get(proposed_rel.get("source_name"), proposed_rel.get("source_name"))
        ptarget = alias_to_final.get(proposed_rel.get("target_name"), proposed_rel.get("target_name"))
        candidate_key = (ptype, psource, ptarget)
        if candidate_key in accepted_relation_keys:
            final_relation = final_relation_by_key.get(candidate_key)
            if final_relation is not None:
                for summary_field in ("evidence_summary", "provenance_summary"):
                    if proposed_rel.get(summary_field):
                        final_relation[summary_field] = proposed_rel[summary_field]
        else:
            rejected_llm_relations.append({
                "type": ptype,
                "source_name": proposed_rel.get("source_name"),
                "target_name": proposed_rel.get("target_name"),
                "reason": "Not supported by an input relation with the same type, direction, and canonical endpoints; excluded from the consolidated graph."
            })

    # Keep invalid input relation details in report; they are not silently
    # converted into unsupported graph edges.
    validation = _validate_graph(final_nodes, final_relations, schema_entities,
                                 schema_relations, parent)
    unresolved_alignment = alignment.get("unresolved", [])
    if unresolved_alignment:
        validation["issues"].append({"check": "unresolved_entity_alignment",
                                     "count": len(unresolved_alignment),
                                     "details": unresolved_alignment})
        validation["passed"] = False
    if invalid_input_relations:
        validation["issues"].append({"check": "unresolved_input_relations",
                                     "count": len(invalid_input_relations),
                                     "details": invalid_input_relations})
        validation["passed"] = False
    report = {
        "entities": {"merged": merged_entity_report,
                     "preserved": preserved_entity_report,
                     "unresolved": alignment.get("unresolved", [])},
        "relations": {"merged": merged_relation_report,
                      "preserved": preserved_relation_report,
                      "unresolved": invalid_input_relations,
                      "rejected": rejected_llm_relations},
        "validation": validation,
    }
    result = {"ontology": {"nodes": final_nodes, "relations": final_relations},
              "consolidation_report": report}
    return json.dumps(result, ensure_ascii=False, indent=2)

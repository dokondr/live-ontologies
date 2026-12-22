from __future__ import annotations
from dataclasses import dataclass, field 
from live_ontologies.llm import LLM
from .ontology_prompts import (
    ontology_creation_prompt,
    ontology_alignment_prompt,
    ontology_consolidation_prompt,
)
import pandas as pd
import json
from .ontology_validation import repair_and_validate_consolidated_ontology


def _load_json(json_text: str) -> dict:
    return json.loads(json_text)


def _unique_sources(values):
    result = []
    for value in values:
        if isinstance(value, list):
            candidates = value
        elif value:
            candidates = [value]
        else:
            candidates = []
        for candidate in candidates:
            if candidate and candidate not in result:
                result.append(candidate)
    return result


def _get_schema_source(item, default=""):
    """Read schema_source, accepting source_document in legacy input files."""
    return item.get("schema_source", item.get("source_document", default))


def _rename_schema_source_keys(value):
    """Recursively rename the legacy source_document key in JSON data."""
    if isinstance(value, dict):
        if "source_document" in value:
            value.setdefault("schema_source", value["source_document"])
            value.pop("source_document", None)
        for child in value.values():
            _rename_schema_source_keys(child)
    elif isinstance(value, list):
        for child in value:
            _rename_schema_source_keys(child)
    return value


def _normalize_ontology_labels(value, ontology_a_name, ontology_b_name):
    """Replace generic ontology identifiers with caller-supplied names."""
    labels = {
        "1": ontology_a_name,
        "2": ontology_b_name,
        "ontology_1": ontology_a_name,
        "ontology_2": ontology_b_name,
        "ontology_a": ontology_a_name,
        "ontology_b": ontology_b_name,
    }
    if isinstance(value, dict):
        for key, child in list(value.items()):
            if key in ("source", "ontology") and isinstance(child, str):
                value[key] = labels.get(child, child)
            else:
                _normalize_ontology_labels(child, ontology_a_name, ontology_b_name)
    elif isinstance(value, list):
        for child in value:
            _normalize_ontology_labels(child, ontology_a_name, ontology_b_name)
    return value


def _normalize_alignment_labels(data, ontology_1_name, ontology_2_name):
    """Normalize node labels and unmatched-group keys in an alignment result."""
    labels = {
        "1": ontology_1_name,
        "2": ontology_2_name,
        "ontology_1": ontology_1_name,
        "ontology_2": ontology_2_name,
    }

    def visit(value):
        if isinstance(value, dict):
            for key, child in list(value.items()):
                if key == "ontology" and isinstance(child, str):
                    value[key] = labels.get(child, child)
                else:
                    visit(child)
            unmatched = value.get("unmatched")
            if isinstance(unmatched, dict):
                for old_key, new_key in (("ontology_1", ontology_1_name),
                                         ("ontology_2", ontology_2_name),
                                         ("1", ontology_1_name),
                                         ("2", ontology_2_name)):
                    if old_key in unmatched and old_key != new_key:
                        old_items = unmatched.pop(old_key)
                        unmatched.setdefault(new_key, []).extend(old_items)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(data)
    return data


def _add_instance_schema_sources(json_text: str, schema_json: str) -> str:
    """Set each extracted node/relation schema origin from its schema definition."""
    data = _rename_schema_source_keys(_load_json(json_text))
    schema = _load_json(schema_json)["schema"]
    entity_origins = {x["name"]: _get_schema_source(x, schema.get("name", ""))
                      for x in schema.get("entities", [])}
    relation_origins = {x["edge_type"]: _get_schema_source(x, schema.get("name", ""))
                        for x in schema.get("relations", [])}
    for node in data.get("nodes", []):
        node["schema_source"] = entity_origins.get(node.get("type"), schema.get("name", ""))
    for relation in data.get("relations", []):
        relation["schema_source"] = relation_origins.get(relation.get("type"), schema.get("name", ""))
    return json.dumps(data, ensure_ascii=False, indent=2)


def _add_alignment_schema_sources(json_text: str,
                                  ontology_1_json: str,
                                  ontology_1_name: str,
                                  ontology_2_json: str,
                                  ontology_2_name: str) -> str:
    """Add schema-source metadata using caller-supplied ontology names."""
    data = _rename_schema_source_keys(_load_json(json_text))
    _normalize_alignment_labels(data, ontology_1_name, ontology_2_name)
    alignment = data.get("alignment", data)
    source_map = {}
    for label, raw in ((ontology_1_name, ontology_1_json),
                       (ontology_2_name, ontology_2_json)):
        for node in _load_json(raw).get("nodes", []):
            source_map[(label, node.get("type"), node.get("name"))] = _get_schema_source(node)

    def add_origin(item, label):
        origin = source_map.get((str(label), item.get("type"), item.get("name")))
        if origin:
            item["schema_source"] = origin
        return origin

    for category in ("matches", "distinct", "unresolved"):
        for group in alignment.get(category, []):
            origins = []
            for item in group.get("entities", []):
                origin = add_origin(item, item.get("ontology", ""))
                if origin:
                    origins.extend(_unique_sources([origin]))
            canonical = group.get("canonical_entity")
            if isinstance(canonical, dict) and origins:
                canonical["schema_source"] = _unique_sources(origins)

    unmatched = alignment.get("unmatched", {})
    if isinstance(unmatched, dict):
        for label, raw in ((ontology_1_name, ontology_1_json),
                           (ontology_2_name, ontology_2_json)):
            for item in unmatched.get(label, []):
                add_origin(item, label)
    elif isinstance(unmatched, list):
        for item in unmatched:
            add_origin(item, item.get("ontology", ""))
    return json.dumps(data, ensure_ascii=False, indent=2)


def _add_consolidated_schema_sources(json_text: str,
                                     ontology_a_json: str,
                                     ontology_a_name: str,
                                     ontology_b_json: str,
                                     ontology_b_name: str,
                                     alignment_json: str) -> str:
    """Preserve schema origins and normalize source labels to ontology_a/b."""
    data = _rename_schema_source_keys(_load_json(json_text))
    _normalize_ontology_labels(data, ontology_a_name, ontology_b_name)
    ontology = data.get("ontology", data)
    inputs = [_load_json(ontology_a_json), _load_json(ontology_b_json)]
    alignment_data = _load_json(alignment_json)
    alignment = alignment_data.get("alignment", alignment_data)

    node_origins = {}
    for source in inputs:
        for node in source.get("nodes", []):
            origin = _get_schema_source(node)
            for name in [node.get("name")] + node.get("aliases", []):
                if name and origin:
                    node_origins.setdefault(name, []).append(origin)

    for match in alignment.get("matches", []):
        canonical = match.get("canonical_entity", {}).get("name")
        if canonical:
            origins = []
            for item in match.get("entities", []):
                origins.extend(_unique_sources([node_origins.get(item.get("name"), [])]))
            node_origins.setdefault(canonical, []).extend(origins)

    for node in ontology.get("nodes", []):
        origins = _unique_sources([_get_schema_source(node), node_origins.get(node.get("name"), [])])
        if not origins:
            origins = _unique_sources([node_origins.get(alias, []) for alias in node.get("aliases", [])])
        node["schema_source"] = origins[0] if len(origins) == 1 else origins
        node.pop("source_document", None)

    relation_origins, relation_type_origins = {}, {}
    for source in inputs:
        for rel in source.get("relations", []):
            origin = _get_schema_source(rel)
            key = (rel.get("type"), rel.get("source_name"), rel.get("target_name"))
            if origin:
                relation_origins.setdefault(key, []).append(origin)
                relation_type_origins.setdefault(rel.get("type"), []).append(origin)
    for rel in ontology.get("relations", []):
        key = (rel.get("type"), rel.get("source_name"), rel.get("target_name"))
        origins = _unique_sources([_get_schema_source(rel), relation_origins.get(key, []),
                                   relation_type_origins.get(rel.get("type"), [])])
        rel["schema_source"] = origins[0] if len(origins) == 1 else origins
        rel.pop("source_document", None)

    _rename_schema_source_keys(data)
    return json.dumps(data, ensure_ascii=False, indent=2)

def ontology_to_dfs(json_text):
    """
    Create ontology and entities and relations dataframes
    """
    
    info = json.loads(json_text)
    entity_dir = {}
    types = []
    names = []
    desc = []
    
    nodes = info['nodes']
    for x in nodes:
        types.append(x['type'])
        names.append(x['name'])
        if 'description' in x.keys():
            desc.append(x['description'])
        else:
            desc.append("...")
    
    entity_dir['types'] = types
    entity_dir['names'] = names
    entity_dir['descriptions'] = desc
    
    entities_df = pd.DataFrame(entity_dir)

    rel_dir = {}
    types = []
    source_types = []
    source_names = []
    target_types = []
    target_names = []
    
    for x in info['relations']:
        types.append(x['type'])
        source_types.append(x['source_type'])
        source_names.append(x['source_name'])
        target_types.append(x['target_type'])
        target_names.append(x['target_name'])
    
    rel_dir['type'] = types
    rel_dir['source_type'] = source_types
    rel_dir['source_name'] = source_names
    rel_dir['target_type'] = target_types
    rel_dir['target_name'] = target_names

    relations_df = pd.DataFrame(rel_dir)
    
    return entities_df,relations_df





@dataclass
class Ontology:
    name: str
    version: str
    description: str
    json_text: str
    llm: LLM
    entities_df: pd.DataFrame = field(default_factory=pd.DataFrame) 
    relations_df: pd.DataFrame = field(default_factory=pd.DataFrame) 

    @classmethod
    def consolidate_ontology(cls, consolidated_schema,
                             ontology_a_json,
                             ontology_a_name,
                             ontology_b_json,
                             ontology_b_name,
                             entity_alignment_json,
                             llm):
        prompt = ontology_consolidation_prompt(
            consolidated_schema,
            ontology_a_json,
            ontology_a_name,
            ontology_b_json,
            ontology_b_name,
            entity_alignment_json,
        )

        consolidated_ontology = llm.ask_llm(prompt)
        # Treat the LLM response as a proposal. Rebuild graph edges from the
        # input ontologies, repair identity/endpoints, and validate in Python.
        return repair_and_validate_consolidated_ontology(
            consolidated_ontology,
            ontology_a_json,
            ontology_a_name,
            ontology_b_json,
            ontology_b_name,
            entity_alignment_json,
            consolidated_schema,
        )

    @classmethod
    def align_entities(cls, consolidated_schema_json,
                       ontology_1_json,
                       ontology_1_name,
                       ontology_2_json,
                       ontology_2_name,
                       llm):
        prompt = ontology_alignment_prompt(
            consolidated_schema_json,
            ontology_1_json,
            ontology_1_name,
            ontology_2_json,
            ontology_2_name,
        )

        entity_alignment_json = llm.ask_llm(prompt)
        return _add_alignment_schema_sources(
            entity_alignment_json,
            ontology_1_json,
            ontology_1_name,
            ontology_2_json,
            ontology_2_name,
        )
    
    @classmethod
    def create_ontology_instance(cls, schema, text, llm: LLM, 
                                 name:str = "", version:int = 1, 
                                 description:str = ""):
    

        prompt = ontology_creation_prompt(schema, text)

    
        json_text = llm.ask_llm(prompt)
        json_text = _add_instance_schema_sources(json_text, schema)
        entities_df, relations_df = ontology_to_dfs(json_text)
        
        return cls(
                    name = name,
                    version = version,
                    description = description,
                    json_text = json_text,
                    llm=llm,
                    entities_df = entities_df, 
                    relations_df = relations_df
                ) 
    

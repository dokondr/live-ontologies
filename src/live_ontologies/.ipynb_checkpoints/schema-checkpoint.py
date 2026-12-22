from __future__ import annotations
from dataclasses import dataclass, field 
from live_ontologies.llm import LLM
from live_ontologies import util
from .schema_prompts import (
    schema_creation_prompt,
    schema_update_prompt,
    schema_consolidation_prompt,
)
import pandas as pd
import json


def _schema_payload(json_text: str) -> dict:
    """Parse an LLM schema response and return its mutable JSON object."""
    data = json.loads(json_text)
    if "schema" not in data:
        raise ValueError("Schema response must contain a 'schema' object.")
    return data


def _set_schema_origins(data: dict, schema_name: str,
                        previous_json: str | None = None,
                        updated_names: list[str] | None = None) -> dict:
    """Enforce schema metadata and preserve origins of existing elements."""
    previous = {"entities": {}, "relations": {}}
    if previous_json:
        old = _schema_payload(previous_json)["schema"]
        previous = {
            "entities": {x["name"]: x.get("source_document", old.get("name", "")) for x in old.get("entities", [])},
            "relations": {x["edge_type"]: x.get("source_document", old.get("name", "")) for x in old.get("relations", [])},
        }

    schema = data["schema"]
    schema["name"] = schema_name
    schema["updated"] = list(dict.fromkeys(updated_names or []))

    for item in schema.get("entities", []):
        item["source_document"] = previous["entities"].get(
            item["name"], schema_name
        )
    
    for item in schema.get("relations", []):
        item["source_document"] = previous["relations"].get(
            item["edge_type"], schema_name
        )

    return data

def _json_text(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)

def normalize_value(value):
    if isinstance(value, list):
        return ", ".join(sorted(str(item) for item in value))
    return value
    
def schema_to_dfs(schema_info):
    """ Convert ontology schema to Pandas DataFrame-s.

        Args:
            schema_info - ontology schema JSON
            
        Returns: 
            - entity DataFrame
            - relations DataFrame
    """

    ent_dir = {
        'name': [],
        'description': [],
        'parent': [],
        'aliases': []
    }
    
    for x in schema_info['entities']:
        ent_dir['name'].append(x['name']),
        ent_dir['description'].append(x['description']),
        ent_dir['parent'].append(x['parent']),
        
        # Add aliases normalizing list value (for df comarison)
        ent_dir['aliases'].append(normalize_value(x['aliases'])) 
    
    ent_df = pd.DataFrame(ent_dir)
    
    rel_dir = {'edge_type':[], 
               'description':[],
               'source_type':[],
               'target_type':[]
              }
    
    for relation in schema_info["relations"]:
        rel_dir['edge_type'].append(relation['edge_type'])
        rel_dir['description'].append(relation['description'])
        rel_dir['source_type'].append(relation['source_type'])
        rel_dir['target_type'].append(relation['target_type'])
        
    rel_df = pd.DataFrame(rel_dir)

    return ent_df, rel_df


def test_create(text: str, llm: LLM, name: str = "Test"):
    
    # create initial schema 
    json_text = llm.ask_llm(schema_creation_prompt(name), text)
    
    return json_text 

@dataclass
class Schema:
    name: str
    version: str
    description: str
    json_text: str
    llm: LLM
    entities_df: pd.DataFrame = field(default_factory=pd.DataFrame) 
    relations_df: pd.DataFrame = field(default_factory=pd.DataFrame) 

    @classmethod
    def from_text(cls, text: str, llm: LLM, 
                  name:str = "", version:int = 1, 
                 description:str = ""):
        # create initial schema
        if not name:
            raise ValueError("A non-empty schema name is required.")
        prompt = schema_creation_prompt(name)
        json_text = llm.ask_llm(prompt, text)
        data = _set_schema_origins(_schema_payload(json_text), name, updated_names=[])
        json_text = _json_text(data)
        schema_info = data['schema']
        entities_df, relations_df = schema_to_dfs(schema_info)
        
        return cls(
                    name = name,
                    version = version,
                    description = description,
                    json_text = json_text,
                    llm=llm,
                    entities_df = entities_df, 
                    relations_df = relations_df
                ) 

    @classmethod
    def from_json(cls, json_text: str, llm:LLM, 
                  name:str = "", version: int = 1, 
                  description:str =""):
        # restore previously saved schema
        data = _schema_payload(json_text)
        schema_info = data['schema']
        name = name or schema_info.get("name", "")
        data = _set_schema_origins(data, name,
                                   updated_names=schema_info.get("updated", []))
        json_text = _json_text(data)
        schema_info = data['schema']
        entities_df, relations_df = schema_to_dfs(schema_info)

        return cls(
                    name = name, #name,
                    version = version, #version,
                    description = description, #description,
                    json_text = json_text,
                    llm = llm, #llm
                    entities_df = entities_df, 
                    relations_df = relations_df
                ) 

    def compare_schemas(self, other:Schema):
        """ Compare updated schema with schema in the parent schema.
        Check if update additions described by LLM are identical to factual additions. 
        Return check result with additions. 
        """
        # Find my actual additions
        new_entities_fact = util.find_new_rows(other.entities_df, 
                                          self.entities_df)
        new_relations_fact = util.find_new_rows(other.relations_df,
                                           self.relations_df)

        result = True  # for initial scheme
        dct = json.loads(self.json_text)  
        if 'additions' in dct: 
            # Additions as returned by LLM:
            additions = dct['changes']['added']
    
            # Convert LLM additions to dfs
            new_entities_from_llm, new_relations_from_llm = schema_to_dfs(additions)
    
            # Check if additions from schema are identical to factual 
            entities_identical =util.dataframes_identical(new_entities_from_llm,
                                                          new_entities_fact)
            
            relations_identical =util.dataframes_identical(new_relations_from_llm,
                                                           new_relations_fact)
    
            result = entities_identical and relations_identical
        
        return result, new_entities_fact, new_relations_fact

    def update(self, new_text, name: str, description="updated"):
        if not name:
            raise ValueError("A non-empty schema name is required for an update.")
        prompt = schema_update_prompt(name, self.json_text, new_text)

        json_text = self.llm.ask_llm(prompt)
        data = _schema_payload(json_text)
        old_schema = _schema_payload(self.json_text)["schema"]
        updated_names = list(old_schema.get("updated", []))
        previous_name = old_schema.get("name") or self.name
        if previous_name and previous_name not in updated_names:
            updated_names.append(previous_name)
        if name not in updated_names:
            updated_names.append(name)
        data = _set_schema_origins(data, name, self.json_text, updated_names)
        json_text = _json_text(data)
        schema_info = data['schema']
        entities_df, relations_df = schema_to_dfs(schema_info)
        return Schema (
                            name = name,
                            version = self.version + 1,
                            description= description,
                            json_text = json_text,
                            llm=self.llm,
                            entities_df = entities_df, 
                            relations_df = relations_df          
                        ) 

    
    @classmethod
    def consolidate(cls, schema_x, schema_y, llm: LLM,
                    name:str = "", version:int = 1, 
                    description:str = ""):
        prompt = schema_consolidation_prompt(schema_x.json_text, schema_y.json_text)

        json_text = llm.ask_llm(prompt)
        data = _schema_payload(json_text)
        sx = _schema_payload(schema_x.json_text)["schema"]
        sy = _schema_payload(schema_y.json_text)["schema"]
        updated_names = []
        for source_schema in (sx, sy):
            for source_name in source_schema.get("updated", []) + [source_schema.get("name", "")]:
                if source_name and source_name not in updated_names:
                    updated_names.append(source_name)
        # Build a merged origin lookup; the first schema wins for elements
        # already present there, while elements new in schema_y retain y's origin.
        data = _set_schema_origins(data, name or "Consolidated",
                                   schema_x.json_text, updated_names)
        old_entities = {x["name"] for x in sx.get("entities", [])}
        old_relations = {x["edge_type"] for x in sx.get("relations", [])}
        for item in data["schema"].get("entities", []):
            if item["name"] not in old_entities:
                match = next((x for x in sy.get("entities", []) if x["name"] == item["name"]), None)
                item["source_document"] = (match or {}).get("source_document", sy.get("name", ""))
        for item in data["schema"].get("relations", []):
            if item["edge_type"] not in old_relations:
                match = next((x for x in sy.get("relations", []) if x["edge_type"] == item["edge_type"]), None)
                item["source_document"] = (match or {}).get("source_document", sy.get("name", ""))
        json_text = _json_text(data)
        schema_info = data['schema']
        entities_df, relations_df = schema_to_dfs(schema_info)
        
        return cls(
                    name = name or "Consolidated",
                    version = version,
                    description = description,
                    json_text = json_text,
                    llm=llm,
                    entities_df = entities_df, 
                    relations_df = relations_df
                ) 

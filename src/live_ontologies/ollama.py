from live_ontologies.llm import LLM
import os
import io
import json 
import requests
from ollama import Client
from ollama import chat

class OllamaLLM(LLM):

    def __init__(
        self,
        model_name: str = "gpt-oss:20b"
    ):
        self.model_name = model_name

    def ask_llm(
        self,
        query: str,
        text: str = ""
    ) -> str:

        response = chat(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": f"{query}\n\n{text}"
                }
            ]
        )

        return response.message.content

class OllamaCloudLLM(LLM):

    def __init__(self, model_name="gpt-oss:120b"):
        self.model_name = model_name

    def ask_llm(self, query:str, text:str = "")->str:
        client = Client(
            host="https://ollama.com",
            headers={'Authorization': 'Bearer ' + os.environ.get('OLLAMA_API_KEY')}
        )
        
        messages = [
          {
            'role': 'user',
            'content': query + '\n' +text, 
          },
        ]
    
        output = io.StringIO()
        for part in client.chat(self.model_name, messages=messages, stream=True):
          # print(part['message']['content'], end='', flush=True)
          print(part['message']['content'], end='', flush=True, file=output)
    
        result = output.getvalue()
        output.close()
        return result


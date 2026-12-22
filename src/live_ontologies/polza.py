import os
from openai import OpenAI
from live_ontologies.llm import LLM


class PolzaLLM(LLM):

    def __init__(self, model_name="openai/gpt-oss-120b"):
        self.model_name = model_name

        self.client = OpenAI(
            base_url="https://polza.ai/api/v1",
            api_key=os.environ["POLZA_API_KEY"]
        )

    def ask_llm(self, query: str, text: str = "") -> str:

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "user", "content": query + "\n\n" + text}
            ]
        )

        return response.choices[0].message.content
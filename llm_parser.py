import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

HF_API_KEY = os.getenv("HF_API_KEY")


def parse_question(question, sectors):
    prompt = f"""
User question:
{question}

Available sectors:
{', '.join(sectors)}

Return JSON with:
- sector
- time (this_quarter)
- intent (pipeline)
"""

    headers = {
        "Authorization": f"Bearer {HF_API_KEY}",
        "Content-Type": "application/json"
    }

    data = {
        "inputs": prompt,
        "options": {"use_cache": False}
    }

    url = "https://api-inference.huggingface.co/models/bigcode/starcoderbase"

    resp = requests.post(url, headers=headers, json=data)
    result = resp.json()

    # if already dict
    if isinstance(result, dict):
        return result

    # if list
    if isinstance(result, list):
        result = result[0]

    text = result.get("generated_text", "")

    try:
        return json.loads(text)
    except:
        return {
            "sector": None,
            "time": "this_quarter",
            "intent": "pipeline"
        }

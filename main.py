# bagian yang di-replace di main.py
import re, shlex
from fastapi import FastAPI
from pydantic import BaseModel
import requests, os, json, subprocess
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET","POST","OPTIONS"],
    allow_headers=["*"],
)

GOOGLE_KEY = os.getenv("GOOGLE_API_KEY")

class Query(BaseModel):
    prompt: str

PROMPT_TEMPLATE = """
You are an assistant whose only job is to convert a user's location request into a JSON object.
Return ONLY a single JSON object, no extra text, no apologies, no explanations.

JSON schema:
{
  "query": "<short search phrase suitable for Google Places, e.g. 'sushi near Senayan, Jakarta'>",
  "place_type": "<one of restaurant,cafe,bar,hotel,museum,store,other>",
  "radius": <integer meters, e.g. 2000>,
  "num_results": <integer up to 10>
}

Examples:
User request: "best ramen in Shinjuku"
JSON:
{
  "query": "best ramen near Shinjuku",
  "place_type": "restaurant",
  "radius": 2000,
  "num_results": 5
}

User request: "coffee shops around BSD"
JSON:
{
  "query": "coffee shops near BSD",
  "place_type": "cafe",
  "radius": 2000,
  "num_results": 6
}

Now convert this user request into JSON:

User request: "{USER_PROMPT}"
""".strip()

REFUSAL_PATTERNS = [
    "i can('t| cannot) provide", "i'm sorry", "i cannot", "cannot provide",
    "can't provide", "i do not have", "unable to provide"
]

def call_ollama_for_json(user_prompt: str, model: str = "phi3", timeout: int = 20) -> str:
    prompt = PROMPT_TEMPLATE.replace("{USER_PROMPT}", user_prompt)
    # call ollama CLI - using "ollama run" which prints the model output
    try:
        proc = subprocess.run(
            ["ollama", "run", model, prompt],
            capture_output=True, text=True, timeout=timeout
        )
        return proc.stdout.strip()
    except subprocess.TimeoutExpired:
        return ""

def extract_json_from_text(text: str) -> dict:
    # find first {...} block
    start = text.find('{')
    end = text.rfind('}') + 1
    if start == -1 or end == -1:
        return {}
    candidate = text[start:end]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # try to fix common trailing commas or single quotes
        fixed = candidate.replace("'", '"')
        fixed = re.sub(r",\s*}", "}", fixed)
        fixed = re.sub(r",\s*]", "]", fixed)
        try:
            return json.loads(fixed)
        except:
            return {}

def contains_refusal(text: str) -> bool:
    t = text.lower()
    for p in REFUSAL_PATTERNS:
        if re.search(p, t):
            return True
    return False

def sanitize_query_text(user_prompt: str) -> str:
    # simple sanitize fallback: use prompt as query, normalize "best" -> "best <place_type> near <location>"
    return user_prompt.strip()

@app.post("/search")
def search_place(body: Query):
    user_prompt = body.prompt
    # 1) ask LLM to return structured JSON
    raw = call_ollama_for_json(user_prompt)
    parsed = extract_json_from_text(raw)

    # 2) If model refused or parsed JSON invalid, fallback to simple query from user prompt
    if contains_refusal(raw) or not parsed or "query" not in parsed:
        # fallback
        query_text = sanitize_query_text(user_prompt)
        # try to transform short prompts like "best restaurant in bsd" -> "best restaurants near BSD"
        # very basic replace: "in" -> "near", keep as-is otherwise
        query_text = re.sub(r"\bin\b", "near", query_text, flags=re.IGNORECASE)
        parsed = {
            "query": query_text,
            "place_type": "restaurant",   # generic fallback
            "radius": 2000,
            "num_results": 5
        }

    # 3) Call Google Places Text Search
    places_url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {"query": parsed["query"], "key": GOOGLE_KEY}
    r = requests.get(places_url, params=params, timeout=15)
    try:
        data = r.json()
    except:
        data = {"results": [], "status": "ERROR", "error_message": r.text}

    results = []
    for p in data.get("results", [])[: parsed.get("num_results", 5)]:
        lat = p["geometry"]["location"]["lat"]
        lng = p["geometry"]["location"]["lng"]
        maps_link = f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
        results.append({
            "name": p.get("name"),
            "address": p.get("formatted_address"),
            "rating": p.get("rating"),
            "place_id": p.get("place_id"),
            "lat": lat,
            "lng": lng,
            "maps_link": maps_link
        })

    return {
        "used_parsed_from_llm": ("query" in parsed and not contains_refusal(raw)),
        "llm_raw": raw,
        "parsed_query": parsed,
        "places_api": {
            "status_code": r.status_code,
            "body_status": data.get("status"),
            "error_message": data.get("error_message"),
            "results_count": len(data.get("results", []))
        },
        "places_sample": results
    }

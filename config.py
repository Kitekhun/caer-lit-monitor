import os

def _load_env():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path): return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

_load_env()

SCOPUS_API_KEY    = os.getenv("SCOPUS_API_KEY", "")
SCOPUS_INST_TOKEN = os.getenv("SCOPUS_INST_TOKEN", "")
OA_POLITE_EMAIL   = os.getenv("OA_EMAIL", "kirk.norasak@uky.edu")
S2_API_KEY        = os.getenv("S2_API_KEY", "")

def scopus_configured():   return bool(SCOPUS_API_KEY)
def scopus_institutional(): return bool(SCOPUS_API_KEY and SCOPUS_INST_TOKEN)
def scopus_headers():
    h = {"X-ELS-APIKey": SCOPUS_API_KEY, "Accept": "application/json"}
    if SCOPUS_INST_TOKEN: h["X-ELS-Insttoken"] = SCOPUS_INST_TOKEN
    return h

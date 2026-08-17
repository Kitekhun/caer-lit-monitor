import requests, time
from datetime import datetime, timedelta
from config import (SCOPUS_API_KEY, scopus_configured, scopus_institutional,
                    scopus_headers, OA_POLITE_EMAIL, S2_API_KEY)
from database import paper_exists, doi_exists, insert_paper, log_fetch

TOPICS = {
    "REE from Coal": {
        "oa_queries": [
            "rare earth elements coal",
            "rare earth elements fly ash coal combustion",
            "REE critical minerals coal refuse leaching",
            "rare earth recovery coal mine drainage",
            "lanthanide coal byproduct extraction",
        ],
        "scopus_queries": [
            'TITLE-ABS-KEY("rare earth elements" AND coal)',
            'TITLE-ABS-KEY(REE AND coal AND (leaching OR extraction OR recovery))',
            'TITLE-ABS-KEY("rare earth" AND "fly ash" AND coal)',
            'TITLE-ABS-KEY("critical minerals" AND coal AND (lanthanide OR REE))',
        ],
        "color": "#1565C0", "bg": "#E3F2FD", "icon": "⚗️",
    },
    "Catalytic Graphitization": {
        "oa_queries": [
            "catalytic graphitization coal graphite",
            "coal-derived graphite lithium battery anode",
            "graphitization catalyst iron nickel carbon",
            "mesophase pitch graphitization energy storage",
            "coal tar pitch graphite synthesis",
        ],
        "scopus_queries": [
            'TITLE-ABS-KEY("catalytic graphitization" AND coal)',
            'TITLE-ABS-KEY("coal-derived graphite" AND (anode OR battery OR "energy storage"))',
            'TITLE-ABS-KEY("mesophase pitch" AND graphitization)',
            'TITLE-ABS-KEY(graphitization AND catalyst AND (coal OR carbon OR pitch))',
        ],
        "color": "#2E7D32", "bg": "#E8F5E9", "icon": "🔬",
    },
}

OA_BASE     = "https://api.openalex.org/works"
SCOPUS_BASE = "https://api.elsevier.com/content/search/scopus"
S2_BASE     = "https://api.semanticscholar.org/graph/v1/paper"

def reconstruct_abstract(inv):
    if not inv: return None
    w = {}
    for word, pos in inv.items():
        for p in pos: w[p] = word
    return " ".join(w[k] for k in sorted(w)) if w else None

def get_s2_tldr(doi):
    if not doi: return None
    dc = doi.replace("https://doi.org/","").strip()
    h  = {"x-api-key": S2_API_KEY} if S2_API_KEY else {}
    try:
        r = requests.get(f"{S2_BASE}/DOI:{dc}", params={"fields":"tldr"}, headers=h, timeout=8)
        if r.status_code == 200:
            t = r.json().get("tldr")
            if t and t.get("text"): return t["text"]
    except: pass
    return None

def fetch_oa_query(query, from_date):
    try:
        r = requests.get(OA_BASE, params={
            "search": query,
            "filter": f"from_publication_date:{from_date},type:article",
            "sort": "publication_date:desc", "per_page": 50,
            "select": "id,title,abstract_inverted_index,authorships,primary_location,publication_year,publication_date,doi,cited_by_count,open_access",
            "mailto": OA_POLITE_EMAIL}, timeout=15)
        r.raise_for_status()
        return r.json().get("results", [])
    except Exception as e:
        print(f"[OA] {e}"); return []

def parse_oa(raw, topic):
    pid = raw.get("id","")
    if not pid: return None
    al = raw.get("authorships",[]) or []
    names = [a.get("author",{}).get("display_name","") for a in al[:6]]
    authors = ", ".join(n for n in names if n) + (" et al." if len(al)>6 else "")
    loc = raw.get("primary_location") or {}
    src = loc.get("source") or {}
    return (pid, raw.get("title") or "Untitled",
            reconstruct_abstract(raw.get("abstract_inverted_index")),
            authors, src.get("display_name") or "Unknown Journal",
            raw.get("publication_year"), raw.get("publication_date",""),
            raw.get("doi",""), loc.get("landing_page_url",""), topic,
            None, raw.get("cited_by_count",0),
            1 if (raw.get("open_access") or {}).get("is_oa") else 0,
            None, "OpenAlex", datetime.now().strftime("%Y-%m-%d"))

def fetch_topic_oa(name, cfg, from_date, cb=None):
    new = 0; seen = set()
    for i,q in enumerate(cfg["oa_queries"]):
        if cb: cb(i/len(cfg["oa_queries"]), f"OpenAlex: {q}")
        for raw in fetch_oa_query(q, from_date):
            pid = raw.get("id","")
            if not pid or pid in seen: continue
            seen.add(pid)
            doi = raw.get("doi","")
            if paper_exists(pid) or doi_exists(doi): continue
            row = parse_oa(raw, name)
            if not row: continue
            tldr = get_s2_tldr(doi)
            row = row[:10]+(tldr,)+row[11:]
            insert_paper(row); new += 1; time.sleep(0.2)
        time.sleep(0.4)
    log_fetch(name, "OpenAlex", new); return new

def fetch_scopus_query(query, from_year):
    if not scopus_configured(): return []
    try:
        r = requests.get(SCOPUS_BASE, headers=scopus_headers(), params={
            "query": query, "count": 50,
            "date": f"{from_year}-{datetime.now().year}",
            "subtype": "ar", "sort": "-coverDate",
            "field": "eid,dc:identifier,dc:title,dc:description,dc:creator,authors,prism:publicationName,prism:coverDate,prism:doi,citedby-count,openaccess,authkeywords",
            "view": "COMPLETE" if scopus_institutional() else "STANDARD"}, timeout=20)
        if r.status_code == 200:
            return r.json().get("search-results",{}).get("entry",[])
        elif r.status_code == 429:
            time.sleep(60)
    except Exception as e:
        print(f"[Scopus] {e}")
    return []

def parse_scopus(entry, topic):
    eid = entry.get("eid","")
    if not eid: return None
    al = entry.get("authors",{}).get("author",[])
    if isinstance(al,list) and al:
        names = [a.get("authname","") for a in al[:6]]
        authors = ", ".join(n for n in names if n)+(" et al." if len(al)>6 else "")
    else:
        authors = entry.get("dc:creator","") or "Unknown"
    dr = entry.get("prism:doi","")
    doi = f"https://doi.org/{dr}" if dr and not dr.startswith("http") else dr
    pd_ = entry.get("prism:coverDate","")
    kw = entry.get("authkeywords","")
    return (f"scopus:{eid}", entry.get("dc:title") or "Untitled",
            entry.get("dc:description"), authors,
            entry.get("prism:publicationName") or "Unknown Journal",
            int(pd_[:4]) if pd_ and len(pd_)>=4 else None, pd_,
            doi, f"https://doi.org/{dr}" if dr else "", topic,
            None, int(entry.get("citedby-count") or 0),
            1 if str(entry.get("openaccess","0"))=="1" else 0,
            kw.replace(" | ","; ").strip() if kw else None,
            "Scopus", datetime.now().strftime("%Y-%m-%d"))

def fetch_topic_scopus(name, cfg, from_date, cb=None):
    if not scopus_configured():
        if cb: cb(1.0, "Scopus not configured — skipping.")
        return 0
    new = 0; seen = set(); fy = int(from_date[:4])
    for i,q in enumerate(cfg["scopus_queries"]):
        if cb: cb(i/len(cfg["scopus_queries"]), f"Scopus: {q[:50]}")
        for entry in fetch_scopus_query(q, fy):
            eid = entry.get("eid","")
            if not eid or eid in seen: continue
            seen.add(eid)
            dr = entry.get("prism:doi","")
            doi = f"https://doi.org/{dr}" if dr else ""
            if (doi and doi_exists(doi)) or paper_exists(f"scopus:{eid}"): continue
            row = parse_scopus(entry, name)
            if not row: continue
            tldr = get_s2_tldr(doi)
            row = row[:10]+(tldr,)+row[11:]
            insert_paper(row); new += 1; time.sleep(0.25)
        time.sleep(0.5)
    log_fetch(name, "Scopus", new); return new

def fetch_all(days_back=14, progress_callback=None):
    from_date = (datetime.now()-timedelta(days=days_back)).strftime("%Y-%m-%d")
    totals = {"OpenAlex":0,"Scopus":0}
    for name, cfg in TOPICS.items():
        def _cb(f,m,src,n=name):
            if progress_callback: progress_callback(n,src,f,m)
        totals["OpenAlex"] += fetch_topic_oa(name,cfg,from_date,
            cb=lambda f,m: _cb(f,m,"OpenAlex"))
        totals["Scopus"]   += fetch_topic_scopus(name,cfg,from_date,
            cb=lambda f,m: _cb(f,m,"Scopus"))
    totals["total"] = sum(totals.values()); return totals

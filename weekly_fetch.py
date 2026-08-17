import argparse, sys, os
from datetime import datetime
sys.path.insert(0, os.path.dirname(__file__))
from database import init_db, get_db_stats
from fetcher import fetch_all, TOPICS
from config import scopus_configured, scopus_institutional

def banner(text):
    w = max(len(text)+4,60); print("="*w); print(f"  {text}"); print("="*w)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args()
    banner(f"CAER Literature Monitor  |  {datetime.now():%Y-%m-%d %H:%M}")
    if scopus_institutional():  print("  Scopus: Full institutional access")
    elif scopus_configured():   print("  Scopus: API key only")
    else:                       print("  Scopus: Not configured — OpenAlex only")
    print(f"\n  Fetching last {args.days} days...\n")
    init_db(); bars = {}
    def cb(topic, source, frac, msg):
        key = f"{topic}|{source}"; pct = int(min(frac,1.0)*100)
        bar = "█"*(pct//5)+"░"*(20-pct//5)
        if key not in bars: print(f"\n  ── {topic} ({source}) ──"); bars[key]=True
        print(f"\r  [{bar}] {pct:3d}%  {msg[:55]:<55}", end="", flush=True)
        if frac >= 1.0: print()
    totals = fetch_all(days_back=args.days, progress_callback=cb)
    total_db,_,by_source,last = get_db_stats()
    print(); banner("Complete")
    print(f"\n  New this run : {totals['total']}  (OA: {totals['OpenAlex']} · Scopus: {totals['Scopus']})")
    print(f"  Total in DB  : {total_db}")
    print(f"  Last updated : {last}\n")

if __name__ == "__main__": main()

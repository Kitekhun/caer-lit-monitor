import streamlit as st
import pandas as pd
import time
from database import init_db, get_papers, get_db_stats
from fetcher  import fetch_all, TOPICS
from config   import scopus_configured, scopus_institutional

st.set_page_config(page_title="CAER Literature Monitor", page_icon="🔬",
                   layout="wide", initial_sidebar_state="expanded")
init_db()

st.markdown("""<style>
.paper-card{border-radius:8px;padding:16px 20px;margin-bottom:16px;background:#FAFAFA;
  border:1px solid #E0E0E0;box-shadow:0 1px 4px rgba(0,0,0,.06);}
.paper-title{font-size:1.05rem;font-weight:600;line-height:1.4;}
.paper-meta{font-size:.82rem;color:#555;margin-top:4px;}
.tldr-box{background:#FFF8E1;border-left:3px solid #FFA000;padding:8px 12px;
  border-radius:4px;font-size:.9rem;margin:8px 0;}
.kw-box{background:#F3E5F5;border-left:3px solid #8E24AA;padding:6px 12px;
  border-radius:4px;font-size:.82rem;margin:6px 0;}
.badge{border-radius:12px;padding:2px 9px;font-size:.72rem;font-weight:700;
  display:inline-block;margin-right:4px;}
.badge-oa{background:#E8F5E9;color:#2E7D32;}
.badge-scopus{background:#E8EAF6;color:#283593;}
.badge-oasrc{background:#E3F2FD;color:#1565C0;}
.topic-header{padding:10px 16px;border-radius:8px;margin-bottom:18px;
  font-weight:600;font-size:1.1rem;}
</style>""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔬 CAER Lit Monitor")
    st.caption("OpenAlex + Scopus (UK Institutional)")
    st.markdown("---")
    if scopus_institutional():
        st.success("✅ Scopus: Full institutional access")
    elif scopus_configured():
        st.warning("⚠️ Scopus: Key set — add InstToken for full access")
    else:
        st.error("🔴 Scopus not configured (OpenAlex only)")

    st.markdown("---")
    days_back = st.select_slider("📅 Papers from the last:",
        options=[7,14,30,60,90], value=14,
        format_func=lambda x: f"{x} days")

    st.markdown("---")
    st.markdown("### 🔄 Manual Fetch")
    st.caption("Dashboard updates automatically every Monday via GitHub Actions. Use this for an immediate refresh.")
    if st.button("⬇️ Fetch Now", use_container_width=True, type="primary"):
        bars = {}; txts = {}
        for tn in TOPICS:
            st.markdown(f"**{tn}**")
            bars[tn] = st.progress(0); txts[tn] = st.empty()
        ph = st.empty()
        def pcb(topic, source, frac, msg):
            bars[topic].progress(min(frac,1.0))
            txts[topic].caption(f"[{source}] {msg}")
        with st.spinner("Querying databases..."):
            totals = fetch_all(days_back=days_back, progress_callback=pcb)
        ph.success(f"✅ {totals['total']} new papers (OA: {totals['OpenAlex']} · Scopus: {totals['Scopus']})")
        time.sleep(1.5); st.rerun()

    st.markdown("---")
    st.markdown("### 🔍 Filters")
    search_term   = st.text_input("Search title / abstract / keywords",
                                   placeholder="e.g. fly ash leaching")
    oa_only       = st.checkbox("Open Access only")
    min_citations = st.number_input("Min. citations", min_value=0, max_value=500, value=0, step=5)

    st.markdown("---")
    total, by_topic, by_source, last_fetch = get_db_stats()
    st.metric("📚 Total Papers", total)
    if last_fetch: st.caption(f"🕐 Last updated: **{last_fetch}**")
    for src, cnt in by_source.items():
        icon = "🔵" if src=="OpenAlex" else ("🟣" if src=="Scopus" else "🟠")
        st.caption(f"{icon} {src}: **{cnt}**")
    st.markdown("---")
    with st.expander("🔑 Scopus Setup (UK Library)"):
        st.markdown("""
1. Register at [dev.elsevier.com](https://dev.elsevier.com) with @uky.edu
2. Click *I want an API Key* (free for academic use)
3. Email **library@uky.edu** for an Institutional Token
4. Add both to Streamlit Cloud → App Settings → Secrets:
```toml
SCOPUS_API_KEY = "your_key"
SCOPUS_INST_TOKEN = "your_token"
```
        """)

# ── Main ──────────────────────────────────────────────────────────────────────
st.title("🔬 CAER Weekly Literature Monitor")
st.markdown("Peer-reviewed digest for **REE from Coal** & **Catalytic Graphitization** — "
            "OpenAlex + Scopus (UK) + Semantic Scholar AI summaries. "
            "**Auto-updates every Monday morning.**")

c1,c2,c3 = st.columns(3)
with c1: st.info("🔵 **OpenAlex**\nFree · 250M papers · No key needed")
with c2:
    if scopus_institutional(): st.success("🟣 **Scopus** ✅\n90M records · Full UK access")
    elif scopus_configured():  st.warning("🟣 **Scopus** ⚠️\nAdd InstToken for full access")
    else:                      st.error("🟣 **Scopus** 🔴\nNot configured — see sidebar")
with c3: st.info("🟡 **Semantic Scholar**\nFree · AI-generated TLDRs")
st.markdown("---")

total, by_topic, by_source, last_fetch = get_db_stats()
all_df = get_papers(days_back=days_back)
m1,m2,m3,m4,m5 = st.columns(5)
with m1: st.metric("📚 Total",    total)
with m2: st.metric("🔵 OpenAlex", by_source.get("OpenAlex",0))
with m3: st.metric("🟣 Scopus",   by_source.get("Scopus",0))
with m4: st.metric("🔓 OA %",    f"{round(all_df['is_oa'].mean()*100) if len(all_df) else 0}%")
with m5: st.metric("💡 AI TLDRs", int(all_df["tldr"].notna().sum()) if len(all_df) else 0)
st.markdown("---")

tabs = st.tabs(["⚗️  REE from Coal", "🔬  Catalytic Graphitization"])
for tab, (topic_name, config) in zip(tabs, TOPICS.items()):
    with tab:
        st.markdown(f"<div class='topic-header' style='background:{config['bg']};color:{config['color']};'>"
                    f"{config['icon']} {topic_name} &nbsp;|&nbsp; Last {days_back} days</div>",
                    unsafe_allow_html=True)
        df = get_papers(topic=topic_name, days_back=days_back,
                        search_term=search_term or None,
                        oa_only=oa_only, min_citations=min_citations)
        if df.empty:
            st.info("No papers yet — the GitHub Action fetches every Monday, "
                    "or click **Fetch Now** in the sidebar for an immediate pull.")
            continue

        t1,t2,t3,t4,t5 = st.columns(5)
        with t1: st.metric("📄 Papers", len(df))
        with t2: st.metric("🔵 OpenAlex", int((df["source"]=="OpenAlex").sum()))
        with t3: st.metric("🟣 Scopus",   int((df["source"]=="Scopus").sum()))
        with t4: st.metric("🔓 Open Access", int(df["is_oa"].sum()))
        with t5: st.metric("📈 Avg Citations", f"{df['citations'].mean():.1f}")

        # Timeline chart
        if df["pub_date"].notna().any() and len(df) > 2:
            trend = (df[df["pub_date"].notna()].groupby("pub_date")
                     .size().reset_index(name="Papers").sort_values("pub_date"))
            if len(trend) > 1:
                st.markdown("##### 📅 Publication Timeline")
                st.bar_chart(trend.rename(columns={"pub_date":"Date"}).set_index("Date"), height=150)

        # Scopus keyword cloud
        kw_df = df[df["keywords"].notna() & (df["keywords"]!="")]
        if not kw_df.empty:
            from collections import Counter
            all_kw = []
            for s in kw_df["keywords"]: all_kw.extend([k.strip() for k in s.split(";") if k.strip()])
            top_kw = Counter(all_kw).most_common(12)
            if top_kw:
                st.markdown("##### 🏷️ Top Author Keywords *(Scopus)*")
                kc = st.columns(4)
                for i,(kw,cnt) in enumerate(top_kw):
                    with kc[i%4]:
                        st.markdown(f"<span class='badge badge-scopus'>{kw}</span> "
                                    f"<small style='color:#888'>×{cnt}</small>", unsafe_allow_html=True)
                st.markdown("")

        st.markdown(f"---\n### 📋 Papers ({len(df)} results)")
        for _, row in df.iterrows():
            title=row.get("title") or "Untitled"; doi=row.get("doi") or ""; url=row.get("url") or doi or ""
            tldr=row.get("tldr"); abstract=row.get("abstract") or ""
            authors=row.get("authors") or "Unknown"; journal=row.get("journal") or ""
            pub_date=row.get("pub_date") or ""; cites=int(row.get("citations") or 0)
            keywords=row.get("keywords") or ""; src=row.get("source") or "OpenAlex"
            is_oa=bool(row.get("is_oa"))

            src_badge  = "<span class='badge badge-scopus'>🟣 Scopus</span>" if src=="Scopus" \
                         else "<span class='badge badge-oasrc'>🔵 OpenAlex</span>"
            oa_badge   = "<span class='badge badge-oa'>🔓 Open Access</span>" if is_oa else ""
            title_html = (f'<a href="{url}" target="_blank" '
                          f'style="color:{config["color"]};text-decoration:none;">{title}</a>' if url else title)
            meta = " &nbsp;·&nbsp; ".join(filter(None,[
                f"<b>Authors:</b> {authors}" if authors else "",
                f"<b>Journal:</b> {journal}" if journal else "",
                f"<b>Published:</b> {pub_date}" if pub_date else "",
                f"<b>Citations:</b> {cites}" if cites else "",
            ]))
            st.markdown(
                f"""<div class="paper-card" style="border-left:4px solid {config['color']};">
                    <div class="paper-title">{title_html} &nbsp; {src_badge} {oa_badge}</div>
                    <div class="paper-meta">{meta}</div></div>""", unsafe_allow_html=True)
            if tldr:
                st.markdown(f'<div class="tldr-box">💡 <b>AI Summary:</b> {tldr}</div>', unsafe_allow_html=True)
            if keywords:
                kw_html = " &nbsp;·&nbsp; ".join(f"<code>{k.strip()}</code>"
                          for k in keywords.split(";") if k.strip())
                st.markdown(f'<div class="kw-box">🏷️ <b>Keywords:</b> {kw_html}</div>', unsafe_allow_html=True)
            if abstract:
                with st.expander("📄 Full Abstract"):
                    st.write(abstract)
                    if doi: st.markdown(f"[🔗 View Paper]({doi})")
            st.markdown("<br>", unsafe_allow_html=True)

st.markdown("---")
st.caption("📡 OpenAlex (CC0) · Scopus (Elsevier, UK institutional) · "
           "Semantic Scholar · Auto-updated weekly via GitHub Actions · CAER, University of Kentucky")

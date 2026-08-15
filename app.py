import json, re
from pathlib import Path
from datetime import datetime
from urllib.parse import quote_plus
import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup

st.set_page_config(page_title="CandidAI Mobile", page_icon="🤖", layout="centered")

PROFILE=Path("profil.json"); OFFERS=Path("offres.json"); APPS=Path("candidatures.json")
DEFAULT={"cv_text":"","cv_name":"","targets":"assistant administratif, assistant RH, gestionnaire administratif","zone":"Île-de-France","keywords":"alternance, apprentissage","signature":"SE GNING Nicolas"}

def load(p,d):
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8"))
        except: pass
    return d
def save(p,d): p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
profile=load(PROFILE,DEFAULT.copy())
def clean(s): return re.sub(r"\s+"," ",s or "").strip()
def pdf_text(f):
    try:
        import pypdf
        return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(f).pages)
    except: return ""
def search(q,limit=8):
    r=requests.get("https://html.duckduckgo.com/html/?q="+quote_plus(q),headers={"User-Agent":"Mozilla/5.0"},timeout=20)
    soup=BeautifulSoup(r.text,"html.parser")
    return [{"title":clean(a.get_text(" ")),"url":a.get("href")} for a in soup.select("a.result__a")[:limit] if a.get("href")]
def page(url):
    r=requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=15); r.raise_for_status()
    s=BeautifulSoup(r.text,"html.parser")
    for x in s(["script","style","noscript"]): x.decompose()
    return clean(s.title.get_text(" ") if s.title else ""),clean(s.get_text(" "))[:12000]
def score(title,body):
    t=(title+" "+body).lower(); cv=profile["cv_text"].lower(); pts=25; m=[]
    groups=[["administratif","administration","secrétariat"],["ressources humaines","rh","recrutement"],["excel","word","powerpoint","office","outlook"],["organisation","planning","archivage"],["accueil","communication","relation client"],["gestion","suivi","saisie","reporting"]]
    for g in groups:
        f=[w for w in g if w in t and w in cv]
        if f: pts+=min(12,4+2*len(f)); m+=f
    if "alternance" in t or "apprentissage" in t: pts+=12
    return min(99,pts),sorted(set(m))
def message(title):
    return f"""Objet : Candidature – {title}

Bonjour,

Je souhaite vous adresser ma candidature pour le poste de {title} en alternance.

Actuellement à la recherche d'une alternance dans les domaines administratif et RH, je souhaite mettre à profit mes compétences en organisation, gestion administrative, relation client et bureautique. Mes expériences m'ont permis de développer ma rigueur, mon autonomie et mon sens du contact.

Votre offre a retenu mon attention et je serais heureux de pouvoir échanger avec vous afin de vous présenter mon parcours et ma motivation.

Cordialement,

{profile["signature"]}"""

st.title("🤖 CandidAI Mobile")
st.caption("Recherche d'alternance et suivi depuis ton téléphone")

with st.expander("👤 Mon profil",expanded=True):
    f=st.file_uploader("Importer mon CV PDF",type=["pdf"])
    if f:
        txt=pdf_text(f)
        if txt:
            profile["cv_text"]=txt; profile["cv_name"]=f.name; save(PROFILE,profile); st.success("CV enregistré.")
        else: st.error("PDF illisible.")
    profile["targets"]=st.text_input("Postes recherchés",profile["targets"])
    profile["zone"]=st.text_input("Zone",profile["zone"])
    profile["keywords"]=st.text_input("Mots-clés",profile["keywords"])
    profile["signature"]=st.text_input("Signature",profile["signature"])
    if st.button("💾 Enregistrer",use_container_width=True): save(PROFILE,profile); st.success("Enregistré.")

a,b,c=st.tabs(["🔎 Offres","📨 Candidatures","📊 Suivi"])
with a:
    threshold=st.slider("Score minimum",0,100,75)
    if st.button("🚀 Rechercher automatiquement",type="primary",use_container_width=True):
        if not profile["cv_text"]: st.error("Importe ton CV PDF.")
        else:
            offers=load(OFFERS,[]); apps=load(APPS,[])
            known={x.get("url") for x in offers}; knowna={x.get("url") for x in apps}; new=prep=0
            for q in [f'{profile["targets"]} {profile["zone"]} {profile["keywords"]}',f'alternance {profile["targets"]} {profile["zone"]}',f'apprentissage {profile["targets"]} {profile["zone"]}']:
                try: results=search(q)
                except: results=[]
                for r in results:
                    if r["url"] in known: continue
                    try: title,body=page(r["url"])
                    except: title,body=r["title"],""
                    s,m=score(title,body); offer={"date":datetime.now().strftime("%Y-%m-%d %H:%M"),"poste":title or r["title"],"url":r["url"],"score":s,"statut":"Trouvée"}
                    offers.append(offer); known.add(r["url"]); new+=1
                    if s>=threshold and r["url"] not in knowna:
                        apps.append({"date":offer["date"],"poste":offer["poste"],"url":r["url"],"score":s,"statut":"Prête à envoyer","message":message(offer["poste"])}); knowna.add(r["url"]); prep+=1
            save(OFFERS,sorted(offers,key=lambda x:x["score"],reverse=True)); save(APPS,sorted(apps,key=lambda x:x["score"],reverse=True))
            st.success(f"{new} nouvelles offres • {prep} candidatures préparées.")
    for o in load(OFFERS,[])[:20]:
        with st.container(border=True):
            st.markdown(f"**{o['poste']}** — {o['score']}/100")
            st.link_button("Voir l'offre",o["url"],use_container_width=True)
with b:
    apps=load(APPS,[]); ready=[x for x in apps if x.get("statut")=="Prête à envoyer"]
    st.header("📨 Candidatures")
    if not ready: st.info("Aucune candidature prête.")
    for i,x in enumerate(ready):
        with st.container(border=True):
            st.markdown(f"**{x['poste']}** — {x['score']}/100")
            st.text_area("Message",x["message"],height=210,key=f"m{i}")
            st.link_button("📨 Envoyer",x["url"],use_container_width=True)
            if st.button("✅ Confirmer l'envoi",key=f"s{i}",use_container_width=True):
                for row in apps:
                    if row["url"]==x["url"]: row["statut"]="Envoyée"; row["envoyee_le"]=datetime.now().strftime("%Y-%m-%d %H:%M")
                save(APPS,apps); st.rerun()
with c:
    st.header("📊 Suivi")
    apps=load(APPS,[])
    if apps:
        df=pd.DataFrame(apps); st.dataframe(df,use_container_width=True,hide_index=True)
        st.download_button("⬇️ Export CSV",df.to_csv(index=False).encode(), "candidatures.csv","text/csv",use_container_width=True)
    else: st.info("Aucune candidature.")
st.divider(); st.caption("L'envoi ouvre le site concerné et ne contourne pas les CAPTCHA ou protections des plateformes.")

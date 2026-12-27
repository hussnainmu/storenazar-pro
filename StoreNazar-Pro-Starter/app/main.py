from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
import sqlite3, requests, re, csv, io, json, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

DB=os.getenv("STORENAZAR_DB","storenazar.db")
TZ=ZoneInfo("Asia/Karachi")
app=FastAPI(title="StoreNazar Pro API", version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

def now(): return datetime.now(TZ).isoformat(timespec="seconds")
def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS stores(
      id INTEGER PRIMARY KEY, url TEXT UNIQUE NOT NULL, name TEXT, country TEXT,
      platform TEXT, category TEXT, first_detected TEXT, confirmed_launch TEXT,
      discovery_source TEXT, status TEXT, emails TEXT, phones TEXT, whatsapp TEXT,
      socials TEXT, contact_url TEXT, score INTEGER DEFAULT 0, tier TEXT,
      reasons TEXT, services TEXT, saved INTEGER DEFAULT 0, crm_status TEXT DEFAULT 'New Lead',
      notes TEXT DEFAULT '', follow_up TEXT, created_at TEXT)""")
    c.commit(); return c
def normalize(url):
    u=url.strip()
    if not u.startswith(("http://","https://")): u="https://"+u
    p=urlparse(u)
    if not p.hostname: raise ValueError("Invalid URL")
    return f"{p.scheme}://{p.netloc}"
def extract(url):
    headers={"User-Agent":"StoreNazarProBot/0.1 (+public business contact discovery; respect site policies)"}
    r=requests.get(url,headers=headers,timeout=15,allow_redirects=True)
    r.raise_for_status()
    soup=BeautifulSoup(r.text[:2_000_000],"html.parser")
    title=soup.title.get_text(" ",strip=True) if soup.title else urlparse(url).hostname
    text=soup.get_text(" ",strip=True).lower()
    links=[urljoin(url,a.get("href","")) for a in soup.find_all("a",href=True)]
    emails=set(re.findall(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',r.text))
    phones=set()
    for a in soup.select('a[href^="tel:"]'):
        v=a.get("href","")[4:]
        if v: phones.add(v)
    wa=set(x for x in links if "wa.me/" in x or "api.whatsapp.com/" in x)
    socials=[x for x in links if any(d in urlparse(x).netloc.lower() for d in
             ["facebook.com","instagram.com","tiktok.com","linkedin.com","x.com"])]
    platform="Unknown"
    low=r.text.lower()
    if "cdn.shopify.com" in low or "myshopify.com" in low: platform="Shopify"
    elif "woocommerce" in low: platform="WooCommerce"
    elif "wp-content" in low or "wordpress" in low: platform="WordPress"
    elif "hostinger" in low: platform="Hostinger"
    contact=next((x for x in links if any(k in x.lower() for k in ["contact","about-us","contact-us"])), "")
    reasons=[]
    if any(x in text for x in ["coming soon","under construction","launching soon"]): reasons.append("Possible coming-soon or under-construction content")
    if len(soup.find_all("img"))<2: reasons.append("Few visible images; review visual merchandising")
    if not soup.find("meta",attrs={"name":"description"}): reasons.append("Missing meta description")
    if not soup.find("h1"): reasons.append("No clear H1 heading detected")
    if not any("cart" in x.lower() or "checkout" in x.lower() for x in links) and platform in ["Shopify","WooCommerce"]:
        reasons.append("Cart/checkout link not detected in sampled page")
    score=min(100, max(0, 15*len(reasons)+ (10 if not emails else 0) + (10 if not wa else 0)))
    tier="High Opportunity" if score>=60 else "Medium Opportunity" if score>=30 else "Low Opportunity"
    services=[]
    if "Missing meta description" in reasons: services.append("SEO")
    if "Few visible images; review visual merchandising" in reasons: services.append("Product listing and creative")
    if platform in ["Shopify","WooCommerce"]: services.append("Store optimization")
    if not wa and not emails: services.append("Customer support setup")
    status="Coming Soon" if any("coming-soon" in x.lower() for x in reasons) else "Reachable"
    return dict(name=title,url=r.url,platform=platform,emails=sorted(emails),phones=sorted(phones),
      whatsapp=sorted(wa),socials=sorted(set(socials)),contact_url=contact,status=status,
      score=score,tier=tier,reasons=reasons,services=services)
class StoreIn(BaseModel):
    url: str
    country: str|None=None
    category: str|None=None
    source: str="User-submitted URL"
class CRMIn(BaseModel):
    crm_status: str|None=None
    notes: str|None=None
    follow_up: str|None=None
    saved: bool|None=None
@app.get("/",response_class=HTMLResponse)
def home():
    return open("app/static/index.html",encoding="utf-8").read()
@app.get("/api/health")
def health(): return {"status":"ok","timezone":"Asia/Karachi","database":DB}
@app.post("/api/stores")
def add_store(item:StoreIn, background_tasks:BackgroundTasks):
    try: url=normalize(item.url)
    except Exception as e: raise HTTPException(400,str(e))
    c=conn()
    old=c.execute("select id from stores where url=?",(url,)).fetchone()
    if old: return {"id":old["id"],"duplicate":True}
    try: data=extract(url)
    except requests.RequestException as e: raise HTTPException(422,f"Website could not be fetched: {e}")
    c.execute("""INSERT INTO stores(url,name,country,platform,category,first_detected,discovery_source,status,
      emails,phones,whatsapp,socials,contact_url,score,tier,reasons,services,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
      (data["url"],data["name"],item.country,data["platform"],item.category,now(),item.source,data["status"],
       json.dumps(data["emails"]),json.dumps(data["phones"]),json.dumps(data["whatsapp"]),json.dumps(data["socials"]),
       data["contact_url"],data["score"],data["tier"],json.dumps(data["reasons"]),json.dumps(data["services"]),now()))
    c.commit(); sid=c.execute("select id from stores where url=?",(data["url"],)).fetchone()["id"]; c.close()
    return {"id":sid,"duplicate":False,"analysis":data}
@app.get("/api/stores")
def stores(q:str="",country:str="",platform:str="",tier:str="",saved:bool|None=None):
    c=conn(); rows=c.execute("select * from stores order by first_detected desc").fetchall(); c.close()
    out=[]
    for r in rows:
        d=dict(r)
        for k in ["emails","phones","whatsapp","socials","reasons","services"]: d[k]=json.loads(d[k] or "[]")
        if q and q.lower() not in (str(d["name"])+str(d["url"])).lower(): continue
        if country and (d["country"] or "").lower()!=country.lower(): continue
        if platform and d["platform"]!=platform: continue
        if tier and d["tier"]!=tier: continue
        if saved is not None and bool(d["saved"])!=saved: continue
        out.append(d)
    return out
@app.get("/api/stats")
def stats():
    c=conn()
    total=c.execute("select count(*) from stores").fetchone()[0]
    today=c.execute("select count(*) from stores where substr(first_detected,1,10)=?",(datetime.now(TZ).date().isoformat(),)).fetchone()[0]
    high=c.execute("select count(*) from stores where tier='High Opportunity'").fetchone()[0]
    wa=c.execute("select count(*) from stores where whatsapp!='[]'").fetchone()[0]
    email=c.execute("select count(*) from stores where emails!='[]'").fetchone()[0]
    saved=c.execute("select count(*) from stores where saved=1").fetchone()[0]
    c.close(); return dict(total=total,today=today,high=high,whatsapp=wa,email=email,saved=saved)
@app.patch("/api/stores/{sid}")
def update(sid:int, item:CRMIn):
    allowed=["New Lead","Contacted","Replied","Interested","Negotiating","Follow-up Required","Converted","Not Interested"]
    c=conn(); r=c.execute("select id from stores where id=?",(sid,)).fetchone()
    if not r: raise HTTPException(404,"Store not found")
    for k,v in item.model_dump(exclude_none=True).items():
        if k=="crm_status" and v not in allowed: raise HTTPException(400,"Invalid CRM status")
        c.execute(f"update stores set {k}=? where id=?",(int(v) if k=="saved" else v,sid))
    c.commit(); c.close(); return {"ok":True}
@app.get("/api/export.csv")
def export():
    rows=stores()
    f=io.StringIO(); w=csv.DictWriter(f,fieldnames=["name","url","country","platform","first_detected","emails","phones","whatsapp","score","tier","crm_status","notes"])
    w.writeheader()
    for r in rows:
        for k in ["emails","phones","whatsapp"]: r[k]="; ".join(r[k])
        w.writerow({k:r.get(k,"") for k in w.fieldnames})
    return StreamingResponse(iter([f.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=storenazar-leads.csv"})

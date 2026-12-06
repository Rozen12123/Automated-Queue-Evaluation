"""Bounded multi-repository discovery. Public metadata only, no access credentials."""
import json,re,urllib.parse,urllib.request,time,html
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

MW="https://www.metabolomicsworkbench.org"
EBI="https://www.ebi.ac.uk"
GN="https://explorer.gnps2.org"
DI="https://www.omicsdi.org"
DC="https://api.datacite.org/dois"
BS=EBI+"/biostudies/api/v1"
SOURCES={
"workbench":("Metabolomics Workbench",MW,"primary"),
"metabolights":("MetaboLights",EBI+"/metabolights/","primary"),
"massive":("GNPS / MassIVE",GN+"/datasets","primary"),
"omicsdi":("OmicsDI",DI,"index"),
"ega":("EGA (via OmicsDI)", "https://ega-archive.org/","index"),
"dbgap":("NCBI dbGaP","https://www.ncbi.nlm.nih.gov/gap/","primary"),
"datacite":("DataCite (Zenodo / Figshare / Dryad)", "https://commons.datacite.org/","index"),
"biostudies":("BioStudies",EBI+"/biostudies/","index")}
ACCESSION=re.compile(r"^(ST\d{6}|MTBLS\d+|MSV\d{9}|EGAS\d+|EGAD\d+|phs\d+(?:\.v\d+\.p\d+)?|S-[A-Z0-9]+-\d+)$",re.I)
class Plain(HTMLParser):
    def __init__(self):super().__init__();self.out=[]
    def handle_data(self,data):self.out.append(data)
def clean(x,limit=3000):
    if not isinstance(x,(str,int,float)):return ""
    p=Plain();p.feed(str(x))
    return " ".join(" ".join(p.out).split())[:limit]
def url(base,**kw):return base+"?"+urllib.parse.urlencode(kw)
def fetch_json(u,limit=8_000_000,timeout=18):
    req=urllib.request.Request(u,headers={"User-Agent":"AutoResearch/2.0 public-metadata","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        b=r.read(limit+1)
    if len(b)>limit:raise ValueError("metadata response exceeds budget")
    return json.loads(b)
def canonical(i):
    if re.fullmatch(r"ST\d{6}",i,re.I):return "workbench",MW+"/data/DRCCMetadata.php?Mode=Study&StudyID="+i.upper()
    if re.fullmatch(r"MTBLS\d+",i,re.I):return "metabolights",EBI+"/metabolights/"+i.upper()
    if re.fullmatch(r"MSV\d{9}",i,re.I):return "massive",GN+"/"+i.upper()
    if re.fullmatch(r"EGA[SD]\d+",i,re.I):return "ega","https://ega-archive.org/"+("studies/" if i.upper().startswith("EGAS") else "datasets/")+i.upper()
    if re.fullmatch(r"phs\d+(?:\.v\d+\.p\d+)?",i,re.I):return "dbgap","https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id="+i.lower()
    if re.fullmatch(r"10\.\d{4,9}/[^\s]+",i,re.I):return "doi","https://doi.org/"+urllib.parse.quote(i,safe="/")
    if i.startswith("S-"):return "biostudies",EBI+"/biostudies/studies/"+i
    return None,None
def candidate(i,title,source,endpoint,description="",species="",platform="",sample_count=None,extra=None):
    i=clean(i,250);title=clean(title,400)
    if not i or not title:return None
    repo,landing=canonical(i)
    if not repo:return None
    return {"id":i,"repository":repo,"title":title,"url":landing,"sources":[source],"source_urls":[endpoint],
            "description":clean(description),"species":clean(species,250),"platform":clean(platform,250),
            "sample_count":sample_count if str(sample_count).isdigit() else None,"metadata":extra or {}}
ALIASES={"血浆":"plasma","血清":"serum","血液":"blood","孕期":"pregnancy","妊娠":"pregnancy","暴露":"exposure","外暴露":"exposome","代谢组":"metabolomics","脂质组":"lipidomics","糖尿病":"diabetes","肿瘤":"cancer","儿童":"pediatric","队列":"cohort","非靶向":"untargeted"}
def query_terms(query):
    words=re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}",query.lower())
    words += [v for k,v in ALIASES.items() if k in query]
    return list(dict.fromkeys(w for w in words if w not in {"human","homo","sapiens","and","with","has","data","study","lc-ms","ms2","ms1"}))[:12]
def relevant(c,terms):
    text=(c["title"]+" "+c["description"]+" "+str(c["metadata"].get("keywords",""))).lower()
    hits=[w for w in terms if re.search(r"\b"+re.escape(w)+r"\b",text)]
    return hits
def rank(c,terms):
    hits=relevant(c,terms)
    # Retrieval priority, never scientific quality.
    human=bool(re.search(r"homo sapiens|human|9606",c["species"],re.I))
    return (len(hits),human,bool(re.search(r"lc[- ]?ms",c["platform"],re.I)))
def rows_dict(d):
    if isinstance(d,list):return d
    if isinstance(d,dict) and "study_id" in d:return [d]
    if isinstance(d,dict):return [x for x in d.values() if isinstance(x,dict)]
    raise ValueError("unexpected response schema")
def search(source,query,limit,fetch=fetch_json):
    terms=query_terms(query)
    if not terms:raise ValueError("query must contain research keywords")
    first=next((x for x in terms if x not in ("metabolomics","lipidomics","cohort","untargeted")),terms[0])
    # Search terms and returned counts are logged, not fabricated coverage.
    phrase=" ".join(terms[:5]); out=[]; total=None
    if source=="workbench":
        endpoint=MW+"/rest/study/study_title/"+urllib.parse.quote(first,safe="")+"/summary"
        rr=rows_dict(fetch(endpoint));total=len(rr)
        for x in rr:
            c=candidate(x.get("study_id"),x.get("study_title"),source,endpoint,species=x.get("species"),platform=x.get("analysis_type"),sample_count=x.get("number_of_samples"))
            if c:out.append(c)
    elif source=="metabolights":
        endpoint=url(EBI+"/ebisearch/ws/rest/metabolights",query=phrase,format="json",size=min(100,limit*8),fields="id,name,description")
        d=fetch(endpoint);total=d["hitCount"]
        for x in d["entries"]:
            f=x.get("fields",{})
            c=candidate(x.get("id")," ".join(f.get("name",[])),source,endpoint," ".join(f.get("description",[])))
            if c:out.append(c)
    elif source=="massive":
        endpoint=GN+"/api/datasets"
        d=fetch(endpoint,limit=16_000_000);total=d["count"]
        for x in d["datasets"]:
            if x.get("repository")!="MassIVE" or not x.get("metabolomics"):continue
            c=candidate(x.get("accession"),x.get("title"),source,endpoint,species=x.get("species"),extra={"keywords":clean(x.get("keywords")),"instrument":clean(x.get("instrument"))})
            if c:out.append(c)
    elif source=="omicsdi":
        endpoint=url(DI+"/ws/dataset/search",query=phrase+' AND omics_type:"Metabolomics"',size=min(100,limit*12))
        d=fetch(endpoint);total=d["count"]
        for x in d["datasets"]:
            # Literature records may provide leads but are not independently deposited datasets.
            if str(x.get("id","")).startswith("S-EPMC"):continue
            c=candidate(x.get("id"),x.get("title"),source,endpoint,x.get("description"),extra={"indexed_provider":clean(x.get("source"))})
            if c:out.append(c)
    elif source=="ega":
        endpoint=url(DI+"/ws/dataset/search",query=phrase+' AND repository:"EGA"',size=min(100,limit*15))
        d=fetch(endpoint);total=d["count"]
        for x in d["datasets"]:
            if x.get("source")!="ega":continue
            c=candidate(x.get("id"),x.get("title"),source,endpoint,x.get("description"))
            if c:out.append(c)
    elif source=="dbgap":
        endpoint=url("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",db="gap",term=phrase+" AND study[object type]",retmode="json",retmax=min(100,limit*8))
        d=fetch(endpoint)["esearchresult"];total=int(d["count"])
        if d["idlist"]:
            src=url("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",db="gap",id=",".join(d["idlist"]),retmode="json")
            d=fetch(src)["result"]
            for uid in d["uids"]:
                x=d[uid];st=x.get("d_study_results",{})
                if x.get("d_object_type")!="study":continue
                c=candidate(st.get("d_study_id"),st.get("d_study_name"),source,src,
                    extra={"indexed_provider":"dbGaP","retrieval_query_verified":True,"public_catalog_only":True})
                if c:out.append(c)
    elif source=="datacite":
        endpoint=url(DC,query=phrase+" AND types.resourceTypeGeneral:Dataset",**{"page[size]":min(100,limit*8)})
        d=fetch(endpoint);total=d["meta"]["total"]
        for item in d["data"]:
            x=item["attributes"]
            if x.get("types",{}).get("resourceTypeGeneral")!="Dataset":continue
            c=candidate(x.get("doi")," ".join(clean(t.get("title")) for t in x.get("titles",[]) if isinstance(t,dict)),source,endpoint,
                        " ".join(clean(y.get("description")) for y in x.get("descriptions",[]) if y.get("descriptionType")=="Abstract"),
                        extra={"publisher":clean(x.get("publisher")),"year":x.get("publicationYear"),"version_links":[{"relation":y.get("relationType"),"id":clean(y.get("relatedIdentifier"),250)} for y in x.get("relatedIdentifiers",[]) if y.get("relatedIdentifierType")=="DOI" and y.get("relationType") in ("IsVersionOf","HasVersion")]})
            if c:out.append(c)
    elif source=="biostudies":
        endpoint=url(BS+"/search",query=phrase,pageSize=min(100,limit*12))
        d=fetch(endpoint);total=d["totalHits"]
        for x in d["hits"]:
            if str(x.get("accession","")).startswith("S-EPMC"):continue
            c=candidate(x.get("accession"),x.get("title"),source,endpoint,x.get("content"))
            if c:out.append(c)
    else:raise ValueError("unknown source")
    # Local matching requires at least one term and retains actual matched terms.
    out=[c for c in out if relevant(c,terms) or c["metadata"].get("retrieval_query_verified")]
    out.sort(key=lambda c:rank(c,terms),reverse=True)
    for c in out:c["matched_terms"]=relevant(c,terms)
    return out[:limit],{"source":source,"status":"ok","url":endpoint,"reported_hits":total,"matched_in_response":len(out),"selected":min(limit,len(out)),"bounded":True}
def merge(candidates):
    # Accession/DOI only; identical titles do not establish cohort identity.
    by={}
    for c in candidates:
        key=(c["repository"],c["id"].upper())
        if key not in by:by[key]=c;continue
        x=by[key]
        for f in ("sources","source_urls","matched_terms"):x[f]=list(dict.fromkeys(x.get(f,[])+c.get(f,[])))
        for f in ("description","species","platform","sample_count"):
            if not x.get(f):x[f]=c.get(f)
        x["metadata"]={**c["metadata"],**x["metadata"]}
    for x in by.values():
        x["related_versions"]=[y["id"] for y in x["metadata"].get("version_links",[]) if y.get("id")]
    return list(by.values())
def discover(query,sources,limit,explicit=(),fetch=fetch_json,progress=lambda *a:None):
    def one(source):
        start=time.monotonic()
        try:
            cs,log=search(source,query,limit,fetch)
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as ex:
            cs=[];log={"source":source,"status":"error","error":type(ex).__name__,"reason":str(ex)[:160],"selected":0}
        log["seconds"]=round(time.monotonic()-start,2)
        progress("source",log)
        return cs,log
    all_c=[];logs=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for cs,log in pool.map(one,sources):all_c+=cs;logs.append(log)
    for i in explicit:
        repo,u=canonical(i)
        if not repo:continue
        all_c.append({"id":i,"repository":repo,"title":i,"url":u,"sources":["manual"],"source_urls":[],"description":"","species":"","platform":"","sample_count":None,"metadata":{},"matched_terms":[]})
    return merge(all_c),logs

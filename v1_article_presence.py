"""Accession-verified article evidence for V1 binary screening.

Only match specific phrases in relevant methods/results sections, never
broadcast an entire multi-omics paper to every field.  Paper-level evidence
is labelled separately from repository data and actual files.
"""
import re
from accuracy_v11 import linked_literature

# topic -> (eligible section heading, explicit text cue)
COHORT=r"cohort|participant|population|recruit|sample collection|study design|clinical"
SAMPLE=r"sample collection|sample preparation|tissue processing|chemical analys|sample extraction|sample handling|cohort|biospecimen"
ACQ=r"acquisition|mass spectrom|HRMS|LC.MS|chromatograph|non.targeted analysis|instrument"
PROC=r"data processing|data analysis|data filtering|feature|metabolom|HRMS|chemical analys|statistical analysis|clustering|identification|confidence level|confirmation"
STAT=r"statistic|clinical|cohort|outcome|participant|patient cluster|feature and patient"
RULES={
"A2":(COHORT,r"\b(?:women|patients|participants|subjects)\s+(?:were\s+)?recruited\s+from\b|\b(?:for study inclusion|subjects were excluded if|inclusion criteria|exclusion criteria)\b"),
"A3":(COHORT,r"\b\d+\s+(?:women|men|patients|participants|subjects)\b"),
"A4":(COHORT,r"\b(?:followed up|follow.up visits?|loss to follow.up|lost to follow.up|attrition)\b"),
"A5":(COHORT,r"\b(?:repeated measurements|longitudinal|serial samples|samples collected at (?:multiple|different) time|followed prospectively)\b"),
"B1":(COHORT+"|"+SAMPLE,r"\b(?:placenta tissue|placental biopsies|plasma samples|serum samples|urine samples|whole blood)\b"),
"B2":(SAMPLE,r"\b(?:samples|tissue|biopsies)\s+(?:were\s+)?collect(?:ed|ion)\b|\b(?:collection|collected)\b[^.;]{0,75}\b(?:delivery|fasting|venipuncture|morning|weeks? of gestation)\b"),
"B3":(SAMPLE,r"\b(?:stored at|flash frozen|homogenized|centrifuged|solid.liquid extraction|protein precipitation)\b"),
"B4":(SAMPLE,r"\b(?:blinded identifiers|de.identified|barcod\w+|sample tracking|chain of custody|mislabeled|sample rejection)\b"),
"C1":(ACQ,r"\b(?:mass spectrometer|UHPLC|Q.TOF|Orbitrap|LCMS)\b"),
"C2":(ACQ,r"\b(?:UHPLC column|chromatographic column|C18 column|C8 column|gradient elution|flow rate)\b"),
"C3":(ACQ,r"\b(?:positive and negative ionization modes|collision energies|scan range|mass range|resolving power|injection volume)\b"),
"C4":(ACQ,r"\b(?:analy[sz]ed in full scan mode|full.scan mode|full.scan acquisition|MS\s*1\s+(?:data were acquired|acquisition))\b"),
"C5":(ACQ,r"\b(?:data.dependent acquisition\s+MS\s*2|MS/MS spectra.{0,65}were acquired|MS\s*2\s*\(DDA\)\s+was also performed|tandem mass spectra were acquired)\b"),
"C6":(ACQ,r"\b(?:randomized run sequence|randomi[sz]ed injection|injection sequence|run order|batch sequence)\b"),
"D1":(ACQ+"|"+PROC,r"\b(?:pooled QC samples|pooled quality control samples|QC insertion frequency)\b"),
"D2":(ACQ+"|"+PROC+"|"+SAMPLE,r"\b(?:method blanks|solvent blanks|blank subtraction|carryover assessment)\b"),
"D3":(PROC,r"\b(?:coefficient.of.variation|coefficient of variation|CV of intensity|QC RSD|relative standard deviation)\b"),
"D4":(PROC,r"\b(?:mass error, RT deviation|retention time deviation|mass accuracy drift|signal drift|retention time drift)\b"),
"D5":(PROC,r"\b(?:value imputation|imputed values|not detectable|missing values|missingness|detection frequency)\b"),
"D6":(PROC,r"\b(?:data filtering|feature removal|blank subtraction|Z.score normalized|normaliz\w+|batch correction)\b"),
"E1":(PROC,r"\b(?:mass.to.charge ratio|m/z and retention time|molecular formula|DTXSID\d+|InChIKey|HMDB ID|chemical identifiers)\b"),
"E2":(PROC,r"\b(?:identification confidence level|confidence levels? [1-4]|identification evidence.{0,60}tiers|Schymanski)\b"),
"E3":(PROC,r"\b(?:reference (?:and in silico )?MS\s*2\s+librar\w+|spectral librar\w+|reference library searching|confirmation standard mixtures|chemical standards)\b"),
"E4":(PROC,r"\b(?:median (?:feature |sample )?intensit(?:y|ies)|peak area|relative abundance|absolute concentrations?|intensity values)\b"),
"E5":(PROC,r"\b(?:limits? of detection|limits? of quantification|LOD\s*\(estimated|LOQ)\b"),
"F3":(PROC,r"\b(?:Profinder software|MassHunter|NTA WebApp|XCMS|MZmine|Progenesis|Compound Discoverer|MS.DIAL|data processing workflow)\b"),
"G6":(COHORT,r"\brecruited from\s+[^.;]{5,100}?\bhospitals?\b|\b(?:recruited in|resided in|reside in)\s+[^.;]{3,80}"),
"H1":(STAT,r"\bpatients with [a-z -]{3,40} were identified as\b|\b(?:outcomes? (?:were|are) ascertained|clinical diagnosis confirmed|diagnostic criteria|diagnosed using)\b"),
"H2":(STAT,r"\b(?:Wilcoxon (?:two.sample|rank.sum)|false discovery rate|FDR.corrected|Cox regression|logistic regression|linear regression|multiple test comparisons)\b"),
"H3":(STAT,r"\b(?:sensitivity analys[ie]s|independent validation cohort|external validation|replication cohort|cross.validation)\b"),
}
def article_presence(sid, title, records, loader=linked_literature):
    paragraphs,log=loader(sid,title,records)
    if log.get("status")!="accession_linked_fulltext":return {},log
    result={}
    for p in paragraphs:
        heading=p.get("scope","").split("; article explicitly links")[0]
        if not heading or not p.get("url"):continue
        # Do not mix transcriptomic-only/epigenomic-only QC and methods into LC-MS.
        if re.search(r"transcriptom|epigenom|methylation|gene expression|multi.omic",heading,re.I):continue
        text=p["text"]
        for ident,(section,pattern) in RULES.items():
            if not re.search(section,heading,re.I):continue
            for m in re.finditer(pattern,text,re.I):
                before=text[max(0,m.start()-30):m.start()]
                if re.search(r"\b(?:no|not|never|without)\s+(?:\w+\s+){0,2}$",before,re.I):continue
                e={"url":p["url"],"field":"linked article","scope":heading+"; accession-linked paper (reported, not raw-file verification)","quote":text[max(0,m.start()-110):min(len(text),m.end()+170)]}
                if e not in result.setdefault(ident,[]):result[ident].append(e)
                break
    for dest,src in (("G1","A2"),("G2","B1"),("G2","B2"),("G3","E1"),("G3","E2"),("G3","E3"),("G4","E4")):
        if src in result:result.setdefault(dest,[]).extend(result[src])
    return result,log

def merge_presence(items, evidence, log):
    for x in items:
        i=x["id"];ev=evidence.get(i,[])
        if not ev:continue
        # Explicit negative or NMR cannot be silently overridden.
        if x.get("zero_reason") in ("not_applicable","explicit_negative_or_conflict"):continue
        old=x["evidence"];x["evidence"]=(ev[:5]+old[:7])
        if i=="D3":x["criterion"]="是否找到精密度统计方法、报告值或计算值"
        if i=="E5":x["criterion"]="是否找到检出限或定量限定义、估计方法或数值"
        x.update(state="1",status="1",score=1,zero_reason=None,evidence_level="found",
                 reason="关联论文明确报告对应信息（或数据库已有证据）；仅信息存在性，不评价质量或实际谱图。")
    return items

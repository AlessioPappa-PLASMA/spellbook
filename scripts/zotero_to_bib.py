#!/usr/bin/env python3
"""Zotero export (JSON from the zotero.sqlite reader) -> sorted BibTeX files for the Spellbook.

Writes bib/all.bib (deduplicated), bib/topics/<topic>.bib, bib/pappa_publications.bib and
bib/REFERENCES.md (human-readable list per topic). References only: no PDF, no notes, no abstract.
Usage: python scripts/zotero_to_bib.py zotero_export.json
"""
import json, re, sys, unicodedata
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "bib"

# topic -> keywords searched in the title (lower case); first match wins, in this order
TOPICS = [
    ("thermo-diffusive-instabilities", ["thermo-diffusive", "thermodiffusive", "diffusive-thermal", "cellular",
                                        "darrieus", "hydrodynamic instab", "intrinsic flame instab", "lewis number",
                                        "preferential diffusion", "differential diffusion", "flame front instab"]),
    ("kinetic-mechanisms", ["mechanism", "kinetic", "ignition delay", "shock tube", "rate constant", "reaction model",
                            "chemistry of", "oxidation", "skeletal", "reduced chemistry", "laminar burning velocit",
                            "flame speed", "burning velocit"]),
    ("hydrogen-and-ammonia", ["hydrogen", "h2", "ammonia", "nh3", "syngas"]),
    ("flashback-and-stability", ["flashback", "flash-back", "blow-off", "blowoff", "stability", "extinction",
                                 "thermoacoustic", "instabilit"]),
    ("emissions", ["nox", " no ", "emission", "pollutant", "soot", "co "]),
    ("les-turbulence-modelling", ["large eddy", "large-eddy", "les ", "subgrid", "sub-grid", "turbulen",
                                  "smagorinsky", "wall model", "wall law", "thickened flame", "wrinkling"]),
    ("numerics-and-hpc", ["mesh", "adaptation", "adaptive", "numerical", "scheme", "solver", "low-mach",
                          "low mach", "parallel", "projection", "finite volume", "finite-volume", "gpu"]),
    ("dns-and-flame-theory", ["direct numerical", "dns", "premixed flame", "flame stretch", "markstein",
                              "flame structure", "stretch", "curvature", "flamelet"]),
    ("gas-turbines-and-cycles", ["gas turbine", "turbine", "mgt", "cycle", "humidif", "recuperator", "combustor",
                                 "cogeneration", "chp", "power plant", "carbon capture", "exhaust gas recirculation",
                                 "egr"]),
]


def ascii(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def year(d):
    m = re.search(r"(19|20)\d\d", d or "")
    return m.group(0) if m else ""


def topic(title):
    t = " " + title.lower() + " "
    for name, kws in TOPICS:
        if any(k in t for k in kws):
            return name
    return "general-combustion"


def esc(s):
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


TYPE = {"journalArticle": "article", "conferencePaper": "inproceedings", "book": "book", "bookSection": "incollection",
        "thesis": "phdthesis", "report": "techreport", "webpage": "misc", "preprint": "misc", "dataset": "misc"}


def to_bib(it, key):
    typ = TYPE.get(it["type"], "misc")
    if typ == "phdthesis" and "master" in (it.get("thesisType") or "").lower():
        typ = "mastersthesis"
    def name(ln, fn):
        if fn and "," not in ln + fn:
            return f"{ln}, {fn}"
        return "{" + (f"{fn} {ln}" if fn else ln).replace(",", ";") + "}"
    authors = " and ".join(name(ln, fn) for ln, fn, ct in it["creators"]
                           if ct in ("author", "inventor", "presenter")) or \
        " and ".join(name(ln, fn) for ln, fn, ct in it["creators"])
    f = {"author": authors, "title": "{" + it.get("title", "") + "}", "year": year(it.get("date"))}
    if typ == "article":
        f["journal"] = it.get("publicationTitle", "")
    if typ in ("inproceedings", "incollection"):
        f["booktitle"] = it.get("proceedingsTitle") or it.get("bookTitle") or it.get("conferenceName", "")
    for z, b in (("volume", "volume"), ("issue", "number"), ("pages", "pages"), ("publisher", "publisher"),
                 ("DOI", "doi"), ("ISBN", "isbn"), ("reportNumber", "number"), ("institution", "institution")):
        if it.get(z):
            f[b] = it[z]
    if typ in ("phdthesis", "mastersthesis"):
        f["school"] = it.get("university", "")
    if not it.get("DOI") and it.get("url"):
        f["url"] = it["url"]
    body = ",\n".join(f"  {k} = {{{esc(v) if k not in ('title', 'doi', 'url') else v}}}" for k, v in f.items() if v)
    return f"@{typ}{{{key},\n{body}\n}}\n"


def main(src):
    items = json.load(open(src, encoding="utf-8"))
    seen, refs = {}, []
    for it in items:
        if not it.get("title"):
            continue
        ids = [it["type"] + re.sub(r"\W", "", ascii(it["title"]).lower())[:70]] + ([it["DOI"].lower()] if it.get("DOI") else [])
        old = next((seen[i] for i in ids if i in seen), None)
        if old is not None:                      # duplicate: keep the richest record
            old["collections"] = sorted(set(old["collections"]) | set(it["collections"]))
            richer = it.get("DOI") and not old.get("DOI")        # the record with a DOI wins
            for k, v in it.items():
                if k != "collections" and (richer or k not in old):
                    old[k] = v
            for i in ids:
                seen[i] = old
            continue
        for i in ids:
            seen[i] = it
        refs.append(it)
    keys = set()
    for it in refs:
        first = re.sub(r"[^A-Za-z]", "", ascii(it["creators"][0][0].split(",")[0]))[:20] if it["creators"] else "Anon"
        first = first or "Anon"
        w = next((ascii(x) for x in re.findall(r"[A-Za-z]{4,}", it["title"])), "x")
        k = f"{first}{year(it.get('date'))}{w.capitalize()}"
        while k in keys:
            k += "a"
        keys.add(k)
        it["_key"], it["_topic"] = k, topic(it["title"])
    refs.sort(key=lambda r: (r["_key"].lower()))
    OUT.mkdir(exist_ok=True)
    (OUT / "topics").mkdir(exist_ok=True)
    head = "% Spellbook bibliography, generated from the Zotero library by scripts/zotero_to_bib.py. References only.\n\n"
    (OUT / "all.bib").write_text(head + "\n".join(to_bib(r, r["_key"]) for r in refs), encoding="utf-8")
    by = defaultdict(list)
    for r in refs:
        by[r["_topic"]].append(r)
    for t, rs in by.items():
        (OUT / "topics" / f"{t}.bib").write_text(head + "\n".join(to_bib(r, r["_key"]) for r in rs), encoding="utf-8")
    own = [r for r in refs if any(c[0] == "Pappa" for c in r["creators"])]
    extra = (OUT / "manual_own.bib").read_text(encoding="utf-8") if (OUT / "manual_own.bib").exists() else ""
    (OUT / "pappa_publications.bib").write_text(head + "\n".join(to_bib(r, r["_key"]) for r in own) + "\n" + extra,
                                                encoding="utf-8")
    with open(OUT / "all.bib", "a", encoding="utf-8") as fh:
        fh.write("\n" + extra)
    md = ["# Spellbook references", "",
          f"{len(refs)} references from the Zotero library, deduplicated and sorted by topic "
          "(automatic sorting on the title: check before citing). BibTeX files: `all.bib`, `topics/*.bib`, "
          "`pappa_publications.bib`.", ""]
    md += [f"## Publications of A. Pappa ({len(own)} + thesis, AECS 2026 and 3 papers to come: see "
           "`pappa_publications.bib`)", ""]
    for r in sorted(own, key=lambda r: year(r.get("date")), reverse=True):
        src = r.get("publicationTitle") or r.get("proceedingsTitle") or ""
        doi = f" [doi:{r['DOI']}](https://doi.org/{r['DOI']})" if r.get("DOI") else ""
        md.append(f"- {', '.join(c[0] for c in r['creators'])} ({year(r.get('date'))}). {r['title']}. *{src}*.{doi}")
    md.append("")
    order = [t for t, _ in TOPICS] + ["general-combustion"]
    for t in order:
        rs = sorted(by.get(t, []), key=lambda r: (year(r.get("date")), r["_key"]), reverse=True)
        if not rs:
            continue
        md += [f"## {t.replace('-', ' ').capitalize()} ({len(rs)})", ""]
        for r in rs:
            au = ", ".join(c[0] for c in r["creators"][:3]) + (" et al." if len(r["creators"]) > 3 else "")
            src = r.get("publicationTitle") or r.get("proceedingsTitle") or r.get("university") or r.get("publisher", "")
            doi = f" [doi:{r['DOI']}](https://doi.org/{r['DOI']})" if r.get("DOI") else ""
            md.append(f"- {au} ({year(r.get('date'))}). {r['title']}. *{src}*.{doi} `{r['_key']}`")
        md.append("")
    (OUT / "REFERENCES.md").write_text("\n".join(md), encoding="utf-8")
    print(len(refs), "references;", {t: len(v) for t, v in by.items()}, "own:", len(own))


if __name__ == "__main__":
    main(sys.argv[1])

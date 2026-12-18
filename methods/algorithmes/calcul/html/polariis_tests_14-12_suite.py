"""Suite des tests du 14/12.
G. Archiver les matrices d'un calcul, puis refaire toutes les analyses de contribution
   avec numpy/scipy seulement (sans projet Brightway), et avec bw2calc seul.
H. Étapes du cycle de vie : pourquoi la contribution par processus (R5) ne suffit pas.
I. Combien de contributions stocker : top-N, seuil par contribution, couverture cumulée.
"""
import json, os, shutil, subprocess, sys, textwrap
import tempfile
os.environ["BRIGHTWAY2_DIR"] = tempfile.mkdtemp(prefix="polariis_tests_14-12_suite_")   # dossier Brightway temporaire (corrigé le 18/12)
import numpy as np
import bw2data as bd
import bw2calc as bc

ARCH = os.path.join(tempfile.mkdtemp(prefix="polariis_archive_"), "archive_calc")   # corrigé le 18/12 : plus de chemin écrit en dur
shutil.rmtree(ARCH, ignore_errors=True); os.makedirs(ARCH)

bd.projects.set_current("polariis_tests_14dec_suite")
for name in list(bd.databases):
    del bd.databases[name]
for m in list(bd.methods):
    del bd.methods[m]

bd.Database("bio").write({
    ("bio", "co2"): {"name": "Carbon dioxide, fossil", "type": "emission", "unit": "kg", "polariis_uuid": "E-CO2"},
    ("bio", "ch4"): {"name": "Methane, fossil", "type": "emission", "unit": "kg", "polariis_uuid": "E-CH4"},
    ("bio", "eau"): {"name": "Water, river", "type": "natural resource", "unit": "m3", "polariis_uuid": "E-H2O"},
})

def proc(db, code, name, unit, meta, exchanges):
    return {(db, code): dict(name=name, unit=unit, type="process", **meta,
                             exchanges=[{"input": (db, code), "amount": 1, "type": "production"}] + exchanges)}

bg = {}
bg.update(proc("bg", "elec", "electricity QC", "kWh", {"polariis_uuid": "BG-ELEC", "commodite": "Electricity", "famille": "Energy"},
               [{"input": ("bio", "co2"), "amount": 0.002, "type": "biosphere"},
                {"input": ("bio", "eau"), "amount": 0.01, "type": "biosphere"}]))
bg.update(proc("bg", "transport", "transport, lorry", "tkm", {"polariis_uuid": "BG-TRUCK", "commodite": "Transport", "famille": "Service"},
               [{"input": ("bio", "co2"), "amount": 0.1, "type": "biosphere"}]))
bd.Database("bg").write(bg)

lib = {}
lib.update(proc("lib", "culture", "orange, culture", "kg", {"polariis_uuid": "N-CULT", "commodite": "Orange", "famille": "Fruit"},
                [{"input": ("bio", "ch4"), "amount": 0.001, "type": "biosphere"},
                 {"input": ("bio", "eau"), "amount": 0.2, "type": "biosphere"},
                 {"input": ("bg", "transport"), "amount": 0.05, "type": "technosphere"}]))
lib.update(proc("lib", "svc", "service de pressage - orange", "kg", {"polariis_uuid": "N-SVC", "commodite": "Pressing service", "famille": "Service",
                "cible": "N-CULT"},
                [{"input": ("bg", "elec"), "amount": 0.05, "type": "technosphere"}]))
lib.update(proc("lib", "jus", "jus d'orange, production", "L", {"polariis_uuid": "N-JUS", "commodite": "Orange juice", "famille": "Beverage"},
                [{"input": ("lib", "culture"), "amount": 2.0, "type": "technosphere"},
                 {"input": ("lib", "svc"), "amount": 2.0, "type": "technosphere"}]))
lib.update(proc("lib", "frigo", "réfrigération à domicile", "L", {"polariis_uuid": "N-FRIGO", "commodite": "Cooling service", "famille": "Service"},
                [{"input": ("bg", "elec"), "amount": 0.3, "type": "technosphere"}]))
# UF : 1 L de jus bu. Chaque input direct porte son étape du cycle de vie (métadonnée de l'échange).
lib.update(proc("lib", "uf", "jus d'orange bu", "L", {"polariis_uuid": "N-UF", "commodite": "Orange juice", "famille": "Beverage"},
                [{"input": ("lib", "jus"), "amount": 1.0, "type": "technosphere", "etape": "production"},
                 {"input": ("bg", "transport"), "amount": 0.5, "type": "technosphere", "etape": "distribution"},
                 {"input": ("lib", "frigo"), "amount": 1.0, "type": "technosphere", "etape": "utilisation"}]))
bd.Database("lib").write(lib)

methodes = {"GWP": [(("bio", "co2"), 1.0), (("bio", "ch4"), 29.8)], "EAU": [(("bio", "eau"), 1.0)]}
for k, cfs in methodes.items():
    bd.Method(("demo", k)).write(cfs)

uf = bd.get_node(database="lib", code="uf")
lca = bc.LCA({uf: 1}, method=("demo", "GWP")); lca.lci(); lca.lcia()
ref = {"GWP": lca.score}
lca.switch_method(("demo", "EAU")); lca.lcia(); ref["EAU"] = lca.score

# ---------- G1. Archiver : matrices + correspondance indices -> UUID POLARIIS + métadonnées ----------
import scipy.sparse as sp
sp.save_npz(f"{ARCH}/A.npz", lca.technosphere_matrix.tocsr())
sp.save_npz(f"{ARCH}/B.npz", lca.biosphere_matrix.tocsr())
cfs = {}
for k in methodes:
    lca.switch_method(("demo", k)); cfs[k] = lca.characterization_matrix.diagonal().tolist()
noeuds = [dict(bd.get_node(id=lca.dicts.activity.reversed[j])) for j in range(lca.technosphere_matrix.shape[1])]
flux = [dict(bd.get_node(id=lca.dicts.biosphere.reversed[i])) for i in range(lca.biosphere_matrix.shape[0])]
aretes = [dict(consommateur=e.output["polariis_uuid"], provider=e.input["polariis_uuid"], quantite=e["amount"],
               etape=e.get("etape")) for n in bd.Database("lib") for e in n.technosphere()]
json.dump(dict(
    colonnes=[{k: n.get(k) for k in ("polariis_uuid", "name", "commodite", "famille", "cible")} for n in noeuds],
    lignes_biosphere=[{k: f.get(k) for k in ("polariis_uuid", "name")} for f in flux],
    cf=cfs, aretes=aretes), open(f"{ARCH}/index.json", "w"), ensure_ascii=False, indent=1)
# Les datapackages que Brightway a lui-même calculés (ce que bw2calc lit)
_, data_objs, _ = bd.prepare_lca_inputs({uf: 1}, method=("demo", "GWP"))
for dp in data_objs:
    src = dp.fs.root_path if hasattr(dp.fs, "root_path") else None
for f in os.listdir(os.path.join(bd.projects.dir, "processed")):
    shutil.copy(os.path.join(bd.projects.dir, "processed", f), ARCH)
uf_id = uf.id
print("G1. Archive :", sorted(os.listdir(ARCH)), "| taille totale",
      sum(os.path.getsize(os.path.join(ARCH, f)) for f in os.listdir(ARCH)), "octets")
print("G1. Référence Brightway : GWP", round(ref["GWP"], 6), "| EAU", round(ref["EAU"], 6))

# ---------- G2. Refaire les analyses avec numpy/scipy seulement, dans un autre processus ----------
code = textwrap.dedent(f'''
import json, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl, collections, sys
assert "bw2data" not in sys.modules and "bw2calc" not in sys.modules
ARCH = "{ARCH}"
A = sp.load_npz(ARCH + "/A.npz").tocsc(); B = sp.load_npz(ARCH + "/B.npz").tocsr()
ix = json.load(open(ARCH + "/index.json"))
cols = [c["polariis_uuid"] for c in ix["colonnes"]]; col = {{u: j for j, u in enumerate(cols)}}
meta = {{c["polariis_uuid"]: c for c in ix["colonnes"]}}
rows = [r["polariis_uuid"] for r in ix["lignes_biosphere"]]
f = np.zeros(A.shape[0]); f[col["N-UF"]] = 1.0
s = spl.spsolve(A, f)                                   # combien de chaque processus pour 1 L bu
for k, c in ix["cf"].items():
    c = np.array(c)
    r6 = B @ s                                          # R6 : inventaire cumulé
    r4 = c * r6                                         # R4 : par flux élémentaire
    r5 = (c @ B) * s                                    # R5 : par processus
    print(f"G2. {{k}} : score", round(r5.sum(), 6), "| R4 par flux", {{rows[i]: round(v, 6) for i, v in enumerate(r4) if v}})
    for cle in ("commodite", "famille"):
        g = collections.defaultdict(float)
        for j, v in enumerate(r5): g[meta[cols[j]][cle]] += v
        print(f"    par {{cle}} :", {{a: round(b, 6) for a, b in g.items() if b}})
# R1 de tous les produits d'un coup (une résolution transposée par indicateur), puis étapes et cibles
c = np.array(ix["cf"]["GWP"]); lam = spl.spsolve(A.T.tocsc(), B.T @ c)
r1 = {{u: lam[j] for u, j in col.items()}}
etapes = collections.defaultdict(float)
for a in ix["aretes"]:
    if a["consommateur"] == "N-UF": etapes[a["etape"]] += a["quantite"] * r1[a["provider"]]
print("G2. GWP par étape du cycle de vie :", {{k: round(v, 6) for k, v in etapes.items()}}, "| somme", round(sum(etapes.values()), 6))
# Par ingrédient, service auxiliaire compris (la cible du service est une métadonnée)
ingr = collections.defaultdict(float)
for a in ix["aretes"]:
    if a["consommateur"] == "N-JUS":
        cible = meta[a["provider"]].get("cible") or a["provider"]
        ingr[meta[cible]["name"]] += a["quantite"] * r1[a["provider"]]
print("G2. GWP du jus produit par ingrédient, pressage rattaché à l'orange :", {{k: round(v, 6) for k, v in ingr.items()}})
''')
out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
print(out.stdout, out.stderr[-500:])

# ---------- G3. bw2calc seul, sur les datapackages archivés, sans projet bw2data ----------
code2 = textwrap.dedent(f'''
import sys, os
import tempfile; os.environ["BRIGHTWAY2_DIR"] = tempfile.mkdtemp()   # aucun projet Brightway
import bw_processing as bwp, bw2calc as bc
from fsspec.implementations.zip import ZipFileSystem
ARCH = "{ARCH}"
dps = [bwp.load_datapackage(ZipFileSystem(os.path.join(ARCH, f))) for f in sorted(os.listdir(ARCH)) if f.endswith(".zip") and not f.startswith("demoe")]
lca = bc.LCA({{{uf_id}: 1}}, data_objs=dps); lca.lci(); lca.lcia()
import bw2data as bd; print("G3. bw2calc dans un dossier Brightway vide (projets :", [p.name for p in bd.projects], ") : GWP", round(lca.score, 6))
''')
out = subprocess.run([sys.executable, "-c", code2], capture_output=True, text=True)
print(out.stdout, out.stderr[-800:])

# ---------- H. Étapes : R5 regroupe l'électricité des deux étapes ----------
lca.switch_method(("demo", "GWP")); lca.lcia()
elec = bd.get_node(database="bg", code="elec")
r5_elec = float(lca.characterized_inventory[:, lca.dicts.activity[elec.id]].sum())
print("H. R5 de l'électricité, toutes étapes confondues :", round(r5_elec, 6),
      "-> R5 ne dit pas quelle part vient du pressage (production) et laquelle du frigo (utilisation)")

# ---------- I. Combien de contributions stocker ----------
def regles(contrib, n=20, seuil=0.01, couverture=0.95, n_min=20, n_max=500):
    tot = np.abs(contrib).sum(); o = np.argsort(-np.abs(contrib)); part = np.abs(contrib[o]) / tot
    cum = np.cumsum(part); cov = lambda k: f"{k} gardées, {100*float(cum[k-1]) if k else 0:.0f} %"
    b = int((part >= seuil).sum())
    c = int(np.searchsorted(cum, couverture) + 1)
    d = min(max(c, n_min), n_max)
    return " | ".join([cov(n), cov(b), cov(c), cov(d)])
rng = np.random.default_rng(1)
cas = {"concentré (3 processus font 90 %)": np.r_[[50, 25, 15], rng.random(997) * 10 / 498.5 / 1],
       "étalé (1 000 processus à 0,1 %)": np.full(1000, 0.1),
       "avec crédits (substitution, absorption de CO2)": np.r_[[60, -30, 25, 20], rng.random(996) * 25 / 498]}
print("I. contributions gardées : top-20 | seuil 1 % par contribution | couverture 95 % | hybride (couverture 95 %, au moins 20, au plus 500) -> couverture atteinte")
for k, v in cas.items():
    print("  ", k, ":", regles(v))

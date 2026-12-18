# -*- coding: utf-8 -*-
"""Liaison provisoire de la biosphère BAFU à la biosphère de bw2io (PoC Brightway de POLARIIS, 18/12/2026).

Lit des fichiers ecoSpold 1 de BAFU avec le parseur du notebook de Maxime (import_BAFU_2026_v1_LCA_db.ipynb),
liste les flux élémentaires distincts, et compte ceux qui se relient à biosphere3 (flux d'ecoinvent 3.9) :
  1. directement, par (nom, catégories, unité) ;
  2. après les correspondances ecoinvent 2 -> 3 de bw2io.
Le 18/12, sur 52 fichiers tirés au hasard : 311 flux, 203 reliés directement, 211 après correspondances ;
tous les gaz à effet de serre de l'échantillon reliés. À refaire sur toute la base.

Usage : python polariis_test_liaison_biosphere_bafu_18-12.py <dossier des fichiers ecoSpold> <notebook de Maxime>
Dépendances : bw2data 4.8, bw2io 0.9.17, lxml, stats_arrays. Crée un dossier Brightway temporaire.
"""
import os, sys, json, tempfile, collections
from pathlib import Path
_tmp = tempfile.mkdtemp(prefix="polariis_liaison_")
os.environ["BRIGHTWAY2_DIR"] = _tmp     # dossier Brightway temporaire : bw2data 4.8 lit BRIGHTWAY2_DIR (corrigé le 18/12)
os.environ["BRIGHTWAY_DIR"] = _tmp

ecospold_dir, notebook = Path(sys.argv[1]), Path(sys.argv[2])
nb = json.load(open(notebook, encoding="utf-8"))
cells = {c.get("id"): "".join(c["source"]) for c in nb["cells"]}
code = (cells["1c3a2eff-e976-41e8-aea3-c91705c04425"] + "\n"
        + cells["12012c6c-0e85-4cdd-95fb-2924b20e520e"].split("# Build the index once")[0] + "\n"
        + cells["db71fe58-268f-4fea-a84f-be686d6459e8"].split("# Second pass")[0])
g = {}
exec(code.replace("np.NaN", "np.nan"), g)          # correction NumPy 2

flows = collections.Counter()
files = sorted(ecospold_dir.rglob("*.xml"))   # rglob : descend dans les sous-dossiers, comme le notebook de Maxime
for f in files:
    d = g["parse_ecospold_file"](f, "Bafu 2026 v1", {})
    for e in d["exchanges"]:
        if e["type"] == "biosphere":
            c = e["categories"]
            c = (c[0],) if len(c) > 1 and c[1] == "unspecified" else tuple(c)
            flows[(e["name"], c, e["unit"])] += 1

import bw2data as bd, bw2io as bi
from bw2io.strategies import normalize_biosphere_names, normalize_biosphere_categories, normalize_units
bd.projects.set_current("liaison-bafu")
bi.create_default_biosphere3()
bi.create_core_migrations()
bio = {(a["name"], tuple(a["categories"]), a["unit"]): a["code"] for a in bd.Database("biosphere3")}
keys = list(flows)
db = [{"name": "x", "exchanges": [dict(name=k[0], categories=k[1], unit=k[2], type="biosphere", amount=1.0) for k in keys]}]
db = normalize_units(db); db = normalize_biosphere_categories(db); db = normalize_biosphere_names(db)
after = [(e["name"], tuple(e["categories"]), e["unit"]) for e in db[0]["exchanges"]]

direct = sum(1 for k in keys if k in bio)
linked = {k: bio[a] for k, a in zip(keys, after) if a in bio}
print(f"{len(files)} fichiers, {len(keys)} flux élémentaires distincts")
print(f"reliés directement : {direct} ; après les correspondances ecoinvent 2 -> 3 de bw2io : {len(linked)}")
print("non reliés :")
for k, a in zip(keys, after):
    if a not in bio:
        print("   ", k[0], k[1], k[2], f"({flows[k]} échanges)")
json.dump([{"bafu": list(k), "biosphere3_code": v} for k, v in linked.items()],
          open("correspondance_provisoire_bafu_biosphere3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("correspondance écrite dans correspondance_provisoire_bafu_biosphere3.json")

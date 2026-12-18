"""PoC Brightway de POLARIIS (18/12/2026) — créer la biosphère de calcul et les méthodes IPCC 2021 et EF 3.1 sans ecoinvent.

Pourquoi ce script : avec bw2data 4.8 et bw2io 0.9.17, bw2io.bw2setup() échoue (ValueError) en écrivant les méthodes. Dans le
fichier de méthodes fourni par bw2io (lcia_39_ecoinvent.zip), le nom de chaque méthode et l'identifiant du flux de chaque
facteur sont des listes JSON ; bw2data 4.8 attend des tuples. On convertit les deux, puis on écrit les méthodes.

Vérifié le 18/12 : biosphere3 = 4 709 flux ; IPCC 2021 (32 méthodes) + EF v3.1 (25) = 57 méthodes.
Usage : python polariis_bw_methodes_18-12.py <nom du projet Brightway>     (sans argument : un dossier Brightway temporaire, pour essayer)
"""
import os, sys, json, zipfile, tempfile
from pathlib import Path
if len(sys.argv) < 2:
    os.environ["BRIGHTWAY2_DIR"] = tempfile.mkdtemp(prefix="polariis_methodes_")   # essai : ne touche pas au dossier Brightway de l'utilisateur
import bw2data as bd
import bw2io as bi
from bw2io.importers.base_lcia import LCIAImporter

bd.projects.set_current(sys.argv[1] if len(sys.argv) > 1 else "polariis_methodes_essai")
if "biosphere3" not in bd.databases:
    bi.create_default_biosphere3()
print("biosphere3 :", len(bd.Database("biosphere3")), "flux")

fp = Path(bi.__file__).parent / "data" / "lcia" / "lcia_39_ecoinvent.zip"
data = json.load(zipfile.ZipFile(fp).open("data.json"))
for m in data:
    m["name"] = tuple(m["name"])                                   # nom de la méthode : liste -> tuple
    for e in m["exchanges"]:
        if isinstance(e.get("input"), list):
            e["input"] = tuple(e["input"])                         # identifiant du flux du facteur : liste -> tuple
print("familles disponibles :", sorted({m["name"][0] for m in data if m["name"][0].startswith(("IPCC 2021", "EF v3.1"))}))
# Pour la PoC : les familles principales seulement. Les variantes « no LT » (sans émissions de long terme) et « EN15804 »
# existent aussi ; les ajouter si Lou le demande.
KEEP = ("IPCC 2021", "EF v3.1")
keep = [m for m in data if m["name"][0] in KEEP]
imp = LCIAImporter("lcia_39_ecoinvent")
imp.data = keep
imp.write_methods(overwrite=True)
ipcc = [m for m in bd.methods if m[0] == "IPCC 2021"]
ef = [m for m in bd.methods if m[0] == "EF v3.1"]
print("méthodes écrites :", len(ipcc), "IPCC 2021 +", len(ef), "EF v3.1 =", len(ipcc) + len(ef))
print("GWP100 :", [m for m in ipcc if "GWP100" in m[2]])

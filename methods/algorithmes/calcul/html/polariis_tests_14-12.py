"""Tests du 14/12 : backgrounds mixtes, biosphères, licences, R5 à la demande,
une méthode = un calcul, auxiliaires et shadow flows, librairie publiée référencée."""
import os, tempfile
os.environ["BRIGHTWAY2_DIR"] = tempfile.mkdtemp(prefix="polariis_tests_14-12_")   # dossier Brightway temporaire (corrigé le 18/12) : ne touche pas au tien
import numpy as np
import bw2data as bd
import bw2calc as bc

bd.projects.set_current("polariis_tests_14dec")
for name in list(bd.databases):
    del bd.databases[name]
for m in list(bd.methods):
    del bd.methods[m]

# --- Deux biosphères distinctes : celle d'ecoinvent et celle d'un import BAFU non mappé
bd.Database("bio_ei").write({
    ("bio_ei", "co2"): {"name": "Carbon dioxide, fossil", "type": "emission", "unit": "kg"},
    ("bio_ei", "ch4"): {"name": "Methane, fossil", "type": "emission", "unit": "kg"},
})
bd.Database("bio_bafu").write({
    ("bio_bafu", "co2"): {"name": "Carbon dioxide, fossil", "type": "emission", "unit": "kg"},
})

def proc(db, code, name, unit, exchanges):
    return {(db, code): {"name": name, "unit": unit, "reference product": name, "type": "process",
                         "exchanges": [{"input": (db, code), "amount": 1, "type": "production"}] + exchanges}}

# --- Background "ecoinvent" : électricité + 50 processus jamais utilisés
ei = {}
ei.update(proc("bg_ei", "elec", "electricity QC", "kWh",
               [{"input": ("bio_ei", "co2"), "amount": 0.002, "type": "biosphere"}]))
for k in range(50):
    ei.update(proc("bg_ei", f"inutile_{k}", f"process inutile {k}", "kg",
                   [{"input": ("bio_ei", "co2"), "amount": 1.0, "type": "biosphere"}]))
bd.Database("bg_ei").write(ei)

# --- Background "BAFU" : transport, dont le CO2 pointe vers SA biosphère
bd.Database("bg_bafu").write(proc("bg_bafu", "transport", "transport, lorry", "tkm",
                                  [{"input": ("bio_bafu", "co2"), "amount": 0.1, "type": "biosphere"}]))

# --- Librairie POLARIIS (foreground)
fg = {}
fg.update(proc("lib", "culture", "orange, culture", "kg",
               [{"input": ("bio_ei", "ch4"), "amount": 0.001, "type": "biosphere"},
                {"input": ("bg_bafu", "transport"), "amount": 0.5, "type": "technosphere"}]))
# Service auxiliaire : coefficients calculés à la résolution, par kg d'orange pressée
fg.update(proc("lib", "svc_pressage_orange", "service de pressage - orange", "kg",
               [{"input": ("bg_ei", "elec"), "amount": 0.05, "type": "technosphere"}]))
fg.update(proc("lib", "jus", "jus d'orange", "kg",
               [{"input": ("lib", "culture"), "amount": 2.0, "type": "technosphere"},
                {"input": ("lib", "svc_pressage_orange"), "amount": 2.0, "type": "technosphere"}]))
fg.update(proc("lib", "compote", "compote", "kg",
               [{"input": ("bg_ei", "elec"), "amount": 0.3, "type": "technosphere"}]))
bd.Database("lib").write(fg)

gwp = ("GWP", "seulement biosphère ecoinvent")
bd.Method(gwp).write([(("bio_ei", "co2"), 1.0), (("bio_ei", "ch4"), 29.8)])
gwp_full = ("GWP", "les deux biosphères")
bd.Method(gwp_full).write([(("bio_ei", "co2"), 1.0), (("bio_ei", "ch4"), 29.8), (("bio_bafu", "co2"), 1.0)])
ch4_only = ("CH4", "indicateur bidon")
bd.Method(ch4_only).write([(("bio_ei", "ch4"), 1.0)])

jus = bd.get_node(database="lib", code="jus")
lca = bc.LCA({jus: 1}, method=gwp); lca.lci(); lca.lcia()
print("A. Taille de la matrice A :", lca.technosphere_matrix.shape,
      "-> les 50 processus inutiles d'ecoinvent y sont, alors qu'un seul provider est utilisé")
print("A. GWP du jus, méthode qui ne connaît que la biosphère ecoinvent :", round(lca.score, 6))
lca2 = bc.LCA({jus: 1}, method=gwp_full); lca2.lci(); lca2.lcia()
print("A. GWP du jus, méthode qui couvre aussi la biosphère BAFU      :", round(lca2.score, 6))
print("A. Écart silencieux :", round(lca2.score - lca.score, 6), "kg CO2-eq, aucun avertissement de Brightway")
non_caract = [bd.get_node(id=lca.dicts.biosphere.reversed[i]) for i in range(lca.inventory.shape[0])
              if abs(lca.inventory[i].sum()) > 0
              and lca.characterization_matrix[i, i] == 0]
print("A. Garde-fou possible : flux non caractérisés dans R6 :", [(n['database'], n['name']) for n in non_caract])

# --- B. Licences par système, par atteignabilité dans le graphe
def bases_atteintes(node):
    vu, pile, bases = set(), [node], set()
    while pile:
        n = pile.pop()
        if n.id in vu:
            continue
        vu.add(n.id); bases.add(n["database"])
        for e in n.technosphere():
            if e["amount"] != 0:
                pile.append(e.input)
    return bases - {"lib"}
compote = bd.get_node(database="lib", code="compote")
print("B. Bases atteintes par le jus     :", sorted(bases_atteintes(jus)))
print("B. Bases atteintes par la compote :", sorted(bases_atteintes(compote)))

# --- C. R1, R2, R5 à la demande, R3 depuis R1 + liens
def r1(node, method=gwp_full):
    l = bc.LCA({node: 1}, method=method); l.lci(); l.lcia(); return l.score
def r2(node, method=gwp_full):
    cf = dict(bd.Method(method).load())
    cf = {bd.get_node(database=k[0], code=k[1]).id if isinstance(k, tuple) else k: v for k, v in cf.items()}
    return sum(e["amount"] * cf.get(e.input.id, 0) for e in node.biosphere())
lcaF = bc.LCA({jus: 1}, method=gwp_full); lcaF.lci(); lcaF.lcia()
R1_jus = lcaF.score
# R5 : contribution de chaque processus = s(p) x R2(p) ; une seule résolution par UF
contrib = np.asarray(lcaF.characterized_inventory.sum(axis=0)).ravel()
r5 = {bd.get_node(id=lcaF.dicts.activity.reversed[j])["name"]: contrib[j] for j in np.nonzero(contrib)[0]}
print("C. R1(jus) =", round(R1_jus, 6), "| somme des R5 =", round(sum(r5.values()), 6))
print("C. R5 :", {k: round(v, 6) for k, v in sorted(r5.items(), key=lambda x: -abs(x[1]))})
# R3 : premier niveau, calculé sans aucune résolution à partir de R1 des providers et des quantités
r3 = {e.input["name"]: e["amount"] * r1(e.input) for e in jus.technosphere()}
print("C. R3 (premier niveau) :", {k: round(v, 6) for k, v in r3.items()},
      "| R2(jus) + somme R3 =", round(r2(jus) + sum(r3.values()), 6))
top1 = max(r5.items(), key=lambda x: abs(x[1]))
print("C. Top-1 + reste :", top1[0], round(top1[1], 6), "+ reste", round(R1_jus - top1[1], 6),
      "= R1 (le reste garde la somme juste)")

# --- D. Une seule inventaire (R6), plusieurs méthodes
lcaF.switch_method(ch4_only); lcaF.lcia()
print("D. Même R6, deuxième méthode, sans refaire l'inventaire :", round(lcaF.score, 6))

# --- E. Auxiliaire : exporter le shadow input comme échange compte l'orange deux fois
r1_ok = r1(jus)
faux = bd.get_node(database="lib", code="svc_pressage_orange")
faux.new_edge(input=bd.get_node(database="lib", code="culture"), amount=1.0, type="technosphere").save()
r1_faux = r1(jus)
print("E. R1(jus) correct :", round(r1_ok, 6), "| si le shadow input devient un échange :", round(r1_faux, 6),
      "-> les oranges sont comptées", round((r1_faux - r2(jus)) / (r1_ok - r2(jus)), 3), "fois plus")
for e in faux.technosphere():
    if e.input["code"] == "culture":
        e.delete()

# --- F. Librairie publiée : référencée (une base à part) ou copiée dans l'export
bd.Database("energie_qc_v1").write(proc("energie_qc_v1", "elec_hydro", "electricity, hydro QC", "kWh",
                                        [{"input": ("bio_ei", "co2"), "amount": 0.0005, "type": "biosphere"}]))
pub = bd.get_node(database="energie_qc_v1", code="elec_hydro"); pub["polariis_uuid"] = "uuid-elec-hydro"; pub.save()
copie = bd.Database("lib").new_node(code="elec_hydro_copie", name="electricity, hydro QC", unit="kWh",
                                    type="process", polariis_uuid="uuid-elec-hydro")
copie.save(); copie.new_edge(input=copie, amount=1, type="production").save()
copie.new_edge(input=bd.get_node(database="bio_ei", code="co2"), amount=0.0005, type="biosphere").save()
porteurs = [n for db in ("lib", "energie_qc_v1") for n in bd.Database(db) if n.get("polariis_uuid") == "uuid-elec-hydro"]
print("F. Nœuds Brightway qui portent le même UUID POLARIIS :", [(n["database"], n["code"]) for n in porteurs],
      "-> au réimport, deux résultats pour une même activité")

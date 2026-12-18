"""PoC Brightway de POLARIIS (18/12/2026) — trois pièges de calcul, avec leur sortie attendue et la valeur fausse qu'ils donnent.

Ce script est autonome : il travaille dans un dossier Brightway temporaire et ne touche pas au dossier Brightway de l'utilisateur.
Testé avec bw2data 4.8, bw2calc 4.2.0, bw_processing 2.0 (Python 3.13). Lancement : python polariis_brightway_poc_pieges_18-12.py

  P1 · Une case de la matrice qui cumule deux échanges (variante).
       Un nœud a deux inputs d'électricité liés au même jeu BAFU : Brightway les additionne dans UNE case (provider, nœud).
       bw2calc REMPLACE la valeur d'une case présente dans un datapackage ajouté. Si la variante ne réécrit que l'échange
       remplacé (case -> 0), l'autre échange est effacé sans message. Règle : réécrire chaque case qui change avec sa
       valeur complète dans la variante.
  P2 · Un nœud qui consomme son propre produit (pertes d'un réseau électrique).
       La diagonale de la matrice vaut alors 1 - pertes. R2 (impact direct par unité d'output de référence) se divise par
       l'échange de production (1), pas par la diagonale ; sinon R2 est faux et l'identité R1 = R2 + Σ ne tient plus.
  P3 · Une boucle entre deux nœuds (électricité <-> réseau) : l'identité R1 = R2 + Σ quantité × R1(provider) tient.
"""
import os, tempfile, warnings
warnings.filterwarnings("ignore")
_tmp = tempfile.mkdtemp(prefix="polariis_pieges_")
os.environ["BRIGHTWAY2_DIR"] = _tmp            # dossier Brightway temporaire (variable lue par bw2data)
os.environ["BRIGHTWAY_DIR"] = _tmp
import numpy as np
import bw2data as bd, bw2calc as bc, bw_processing as bwp

bd.projects.set_current("polariis_pieges_18-12")
bd.Database("bio").write({("bio", "co2"): {"name": "co2", "unit": "kilogram", "type": "emission"}})
bd.Method(("m",)).write([(("bio", "co2"), 1.0)])

def proc(db, code, co2, inputs=()):
    """Un processus : production 1, co2 direct, et des inputs (provider, quantité)."""
    exch = [{"input": (db, code), "amount": 1.0, "type": "production"},
            {"input": ("bio", "co2"), "amount": co2, "type": "biosphere"}]
    exch += [{"input": p, "amount": a, "type": "technosphere"} for p, a in inputs]
    return {"name": code, "unit": "kilogram", "type": "process", "exchanges": exch}

def score(demand_node, extra=()):
    fu, objs, _ = bd.prepare_lca_inputs({demand_node: 1}, method=("m",), remapping=False)
    lca = bc.LCA({demand_node.id: 1}, data_objs=objs + list(extra)); lca.lci(); lca.lcia()
    return lca

def overlay(cells):
    """Datapackage de variante : cells = {(provider_id, consumer_id): valeur complète de la case dans la variante}."""
    dp = bwp.create_datapackage(sequential=True)
    dp.add_persistent_vector(matrix="technosphere_matrix",
                             indices_array=np.array(list(cells), dtype=bwp.INDICES_DTYPE),
                             data_array=np.array(list(cells.values()), dtype=float),
                             flip_array=np.ones(len(cells), dtype=bool), name="variante")
    return dp

ok = True
def check(label, got, expected, tol=1e-9):
    global ok
    good = abs(got - expected) <= tol
    ok &= good
    print(f"   {'✓' if good else '✗'} {label} : {got:.6f} (attendu {expected:.6f})")

# --------------------------------------------------------------------------------------------- P1 · case cumulée
print("P1 · Variante sur un nœud dont deux inputs vont au même provider")
bd.Database("bg").write({("bg", "elec"): proc("bg", "elec", 1.0), ("bg", "hydro"): proc("bg", "hydro", 0.1)})
# le nœud N : électricité du pressage 0,03 kWh + électricité du refroidissement 0,02 kWh, toutes deux liées à bg/elec
bd.Database("lib1").write({("lib1", "N"): proc("lib1", "N", 0.0, [(("bg", "elec"), 0.03), (("bg", "elec"), 0.02)])})
N, E, H = (bd.get_node(database=d, code=c) for d, c in (("lib1", "N"), ("bg", "elec"), ("bg", "hydro")))
check("canonique", score(N).score, 0.05)
# la variante remplace SEULEMENT l'électricité du pressage par de l'hydro
bon = overlay({(E.id, N.id): 0.02, (H.id, N.id): 0.03})          # chaque case avec sa valeur complète dans la variante
faux = overlay({(E.id, N.id): 0.0, (H.id, N.id): 0.03})          # « ancienne case -> 0 » : efface aussi le refroidissement
check("variante, cases réécrites en entier (règle)", score(N, [bon]).score, 0.02 * 1.0 + 0.03 * 0.1)
print(f"     valeur si le code se trompe (ancienne case mise à 0) : {score(N, [faux]).score:.6f}")

# --------------------------------------------------------------------------------------------- P2 · auto-consommation
print("P2 · Un réseau qui consomme son propre produit (pertes 0,05 kWh par kWh)")
bd.Database("lib2").write({("lib2", "grid"): proc("lib2", "grid", 0.02, [(("lib2", "grid"), 0.05)])})
G = bd.get_node(database="lib2", code="grid")
lca = score(G)
j = lca.dicts.activity[G.id]
direct = float(np.asarray((lca.characterization_matrix @ lca.biosphere_matrix).sum(axis=0)).ravel()[j])
production = 1.0                                               # l'échange de production du nœud, pas la diagonale
r1, r2 = lca.score, direct / production
check("R1", r1, 0.02 / 0.95)
check("R2 = C·B / échange de production (règle)", r2, 0.02)
check("identité R1 = R2 + 0,05 × R1", r2 + 0.05 * r1, r1)
print(f"     valeur si le code se trompe (C·B / diagonale = {lca.technosphere_matrix.diagonal()[j]:.2f}) : {direct / lca.technosphere_matrix.diagonal()[j]:.6f}")

# --------------------------------------------------------------------------------------------- P3 · boucle à deux nœuds
print("P3 · Boucle électricité <-> réseau")
bd.Database("lib3").write({("lib3", "elec"): proc("lib3", "elec", 0.02, [(("lib3", "reseau"), 0.1)]),
                           ("lib3", "reseau"): proc("lib3", "reseau", 0.0, [(("lib3", "elec"), 1.05)])})
El, Re = bd.get_node(database="lib3", code="elec"), bd.get_node(database="lib3", code="reseau")
r1e, r1r = score(El).score, score(Re).score
check("R1 électricité", r1e, 0.02 / (1 - 0.1 * 1.05))
check("R1 réseau", r1r, 1.05 * 0.02 / (1 - 0.1 * 1.05))
check("identité électricité : 0,02 + 0,1 × R1(réseau)", 0.02 + 0.1 * r1r, r1e)
check("identité réseau : 0 + 1,05 × R1(électricité)", 1.05 * r1e, r1r)

print("Tous les contrôles passent ✓" if ok else "AU MOINS UN CONTRÔLE ÉCHOUE ✗")

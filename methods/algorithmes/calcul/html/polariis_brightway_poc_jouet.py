import os, tempfile, warnings
warnings.filterwarnings("ignore")
os.environ["BRIGHTWAY_DIR"] = tempfile.mkdtemp()
import numpy as np, bw2data as bd, bw2calc as bc

bd.projects.set_current("polariis_poc_jouet")
bd.Database("bio-test").write({
    ("bio-test", "CO2"): {"name": "Carbon dioxide, fossil", "unit": "kg", "type": "emission"},
    ("bio-test", "N2O"): {"name": "Dinitrogen monoxide", "unit": "kg", "type": "emission"},
})
def bg(code, name, unit, co2, prod=1):
    return {"name": name, "unit": unit, "reference product": name, "location": "GLO", "type": "process",
            "exchanges": [{"input": ("bg-test", code), "amount": prod, "type": "production"},
                          {"input": ("bio-test", "CO2"), "amount": co2, "type": "biosphere"}]}
bd.Database("bg-test").write({
    ("bg-test", "elec"): bg("elec", "electricity, low voltage", "kilowatt hour", 0.03),
    ("bg-test", "pommeUS"): bg("pommeUS", "apple", "kilogram", 0.25),
    ("bg-test", "camion"): bg("camion", "transport, freight, lorry", "ton kilometer", 0.12),
    ("bg-test", "engrais"): bg("engrais", "nitrogen fertiliser", "kilogram", 8.0),
    # convention ecoinvent : le traitement d'un dechet a une production negative
    ("bg-test", "compost"): bg("compost", "treatment of biowaste, composting", "kilogram", 0.05, prod=-1),
})
L = "LIB-POC@RUN-1"
def proc(code, name, unit, exch):
    return {"name": name, "unit": unit, "reference product": name, "location": "CA-QC", "type": "process",
            "exchanges": [{"input": (L, code), "amount": 1, "type": "production"}] + exch}
T, B = "technosphere", "biosphere"
bd.Database(L).write({
    (L, "ACT-cult__F-pomme"): proc("ACT-cult__F-pomme", "cultiver une pomme", "kilogram", [
        {"input": ("bg-test", "engrais"), "amount": 0.01, "type": T},
        {"input": ("bg-test", "elec"), "amount": 0.02, "type": T},
        {"input": ("bio-test", "CO2"), "amount": 0.01, "type": B},
        {"input": ("bio-test", "N2O"), "amount": 0.0002, "type": B}]),
    (L, "ACT-mkt__F-pomme"): proc("ACT-mkt__F-pomme", "marche de la pomme", "kilogram", [
        {"input": (L, "ACT-cult__F-pomme"), "amount": 0.7, "type": T},
        {"input": ("bg-test", "pommeUS"), "amount": 0.3, "type": T},
        {"input": ("bg-test", "camion"), "amount": 0.05, "type": T}]),
    (L, "ACT-press__F-jus"): proc("ACT-press__F-jus", "presser une pomme", "kilogram", [
        {"input": (L, "ACT-mkt__F-pomme"), "amount": 1.6, "type": T},
        {"input": ("bg-test", "elec"), "amount": 0.15, "type": T},
        {"input": ("bg-test", "compost"), "amount": -0.2, "type": T}]),  # pelure : quantite negative
})
m = ("GWP-test",); bd.Method(m).register(unit="kg CO2-eq")
bd.Method(m).write([(("bio-test", "CO2"), 1.0), (("bio-test", "N2O"), 273.0)])

# A. Calcul classique, une UF a la fois
acts = {a["code"]: a for a in bd.Database(L)}
def lca_for(act):
    fu, objs, _ = bd.prepare_lca_inputs({act: 1}, method=m)
    lca = bc.LCA(fu, data_objs=objs); lca.lci(); lca.lcia(); return lca
R1 = {c: lca_for(a).score for c, a in acts.items()}

# B. Toutes les UF d'un coup, sens adjoint (resout A^T Y = B^T C une fois par indicateur)
nodes = list(bd.Database(L)) + list(bd.Database("bg-test"))
demands = {f"{n['database']}|{n['code']}": {n.id: 1} for n in nodes}
fu, objs, _ = bd.prepare_lca_inputs(demand={n: 1 for n in nodes}, method=m, remapping=False)
mlca = bc.FastScoresOnlyMultiLCA(demands=demands, method_config={"impact_categories": [m]},
                                 data_objs=objs, direction="adjoint")
next(mlca)                                   # calcule ; mlca.scores est un xarray (LCIA x processes)
for c in acts:
    assert abs(float(mlca.scores.sel(processes=f"{L}|{c}").values.ravel()[0]) - R1[c]) < 1e-9

# C. R2 (direct par unite) et identite R1 = R2 + somme(quantite x R1 du provider)
lca = lca_for(acts["ACT-press__F-jus"])
direct = np.asarray((lca.characterization_matrix @ lca.biosphere_matrix).sum(axis=0)).ravel()
A, ia, ip = lca.technosphere_matrix, lca.dicts.activity, lca.dicts.product
R1_all = {c: R1[c] for c in acts} | {n["code"]: lca_for(n).score for n in bd.Database("bg-test")}
R2 = {bd.get_node(id=i)["code"]: direct[ia[i]] / A[ip[i], ia[i]] for i in ia}
for c, a in acts.items():
    rhs = R2[c] + sum(e["amount"] * R1_all[e.input["code"]] for e in a.technosphere())
    assert abs(rhs - R1[c]) < 1e-9
    print(f"{c:20s} R1={R1[c]:.6f}  R2={R2[c]:.6f}")

# D. Contributions de chaque processus pour 1 kg de jus (R5)
s = lca.supply_array
R5 = {bd.get_node(id=i)["code"]: s[ia[i]] * direct[ia[i]] for i in ia}
print({k: round(v, 6) for k, v in R5.items() if v}, "total", round(lca.score, 6))
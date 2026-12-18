# -*- coding: utf-8 -*-
"""PoC Brightway de POLARIIS (18/12/2026) — le jouet, de bout en bout.

Ce script part des TABLES DE LA LIBRAIRIE proposées le 15-18/12 (noms de tables et de colonnes identiques),
écrit la base Brightway de la librairie, calcule le réseau canonique et une variante par superposition
d'un datapackage, et écrit les résultats R1 / R2 par (système, nœud, indicateur).

Ce qu'il montre :
  - un nœud = une instance d'activité spécifiée × un output de référence (règle du 29/11, correction du 18/12) ;
  - la librairie arrive allouée : quantité d'un échange = quantité du flux × part du nœud / quantité de l'output du nœud ;
  - un déchet va à son traitement avec un signe négatif (convention ecoinvent, traitement à production -1) ;
  - une variante = le canonique + un petit datapackage qui remplace des liens (vérifié dans bw2calc 4.2 : une
    valeur d'un datapackage ajouté REMPLACE celle de la même case, elle ne s'y ajoute pas) ;
  - les nœuds propres à une variante (une deuxième instance) sont écrits dans la même base Brightway ;
  - l'identité R1 = R2 + Σ quantité × R1(provider) tient dans chaque système.
Valeurs inventées ; seul le comportement compte. Dépendances : bw2data 4.8, bw2calc 4.2, bw_processing.
"""
import os, tempfile, sqlite3, warnings
warnings.filterwarnings("ignore")
_tmp = tempfile.mkdtemp(prefix="polariis_jouet_")
os.environ["BRIGHTWAY2_DIR"] = _tmp     # dossier Brightway temporaire : bw2data 4.8 lit BRIGHTWAY2_DIR (corrigé le 18/12)
os.environ["BRIGHTWAY_DIR"] = _tmp
import numpy as np, bw2data as bd, bw2calc as bc, bw_processing as bwp

# ----------------------------------------------------------------------------- 1. les tables de la librairie (sous-ensemble)
db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE Activities (id INTEGER PRIMARY KEY, label TEXT);
CREATE TABLE Flows (id INTEGER PRIMARY KEY, anchor_activity INT, label TEXT, flow_domain TEXT, flow_direction TEXT,
                    flow_type TEXT, flow_nature TEXT, flow_shadow TEXT DEFAULT 'neither');
CREATE TABLE Profils (id INTEGER PRIMARY KEY, label TEXT);
CREATE TABLE BackgroundDatasets (id INTEGER PRIMARY KEY, external_id TEXT, name TEXT);
CREATE TABLE ElementaryFlowMappings (polariis_flow INT, target_code TEXT);   -- simplifié : dans l'UML, source_profil (le flux POLARIIS écrit comme un profil) -> target_flow (FK ExternalElementaryFlows)
CREATE TABLE LibrarySystems (id INTEGER PRIMARY KEY, system_kind TEXT, base_system INT, label TEXT);
CREATE TABLE LibraryActivities (id INTEGER PRIMARY KEY, library INT, activity INT, inherited_profile INT,
                                UNIQUE (library, activity, inherited_profile));
CREATE TABLE LibraryFlowResolutions (library_activity INT, flow INT, quantity REAL, UNIQUE (library_activity, flow));
CREATE TABLE LibraryNodes (id INTEGER PRIMARY KEY, library_activity INT, reference_flow INT, brightway_code TEXT UNIQUE,
                           UNIQUE (library_activity, reference_flow));
CREATE TABLE LibraryAllocationShares (node INT, flow INT, share REAL, UNIQUE (node, flow));
CREATE TABLE LibraryLinks (library_activity INT, system INT, flow INT, provider_node INT, provider_dataset INT,
                           UNIQUE (system, library_activity, flow));
CREATE TABLE LibraryDemands (system INT, resolved_node INT);
CREATE TABLE NodeImpactResults (system INT, node INT, indicator TEXT, statistic TEXT, cumulated REAL, direct REAL,
                                UNIQUE (system, node, indicator, statistic));
""")
def ins(t, **k):
    return db.execute(f"INSERT INTO {t} ({','.join(k)}) VALUES ({','.join('?'*len(k))})", list(k.values())).lastrowid
q = lambda sql, *a: db.execute(sql, a).fetchall()

A = {k: ins("Activities", label=k) for k in ["culture d'orange conventionnelle", "culture d'orange bio", "pressage d'orange", "embouteillage du jus"]}
def F(act, label, domain, direction, ftype="other", nature="Material"):
    return ins("Flows", anchor_activity=A[act], label=label, flow_domain=domain, flow_direction=direction, flow_type=ftype, flow_nature=nature)
f = {
 "cc.orange": F("culture d'orange conventionnelle", "orange", "technosphere", "output", "reference product"),
 "cc.transport": F("culture d'orange conventionnelle", "transport", "technosphere", "input"),
 "cc.CO2": F("culture d'orange conventionnelle", "CO2 fossile", "biosphere", "output", nature="emission"),
 "cc.N2O": F("culture d'orange conventionnelle", "N2O", "biosphere", "output", nature="emission"),
 "cb.orange": F("culture d'orange bio", "orange bio", "technosphere", "output", "reference product"),
 "cb.transport": F("culture d'orange bio", "transport", "technosphere", "input"),
 "cb.CO2": F("culture d'orange bio", "CO2 fossile", "biosphere", "output", nature="emission"),
 "cb.N2O": F("culture d'orange bio", "N2O", "biosphere", "output", nature="emission"),
 "p.jus": F("pressage d'orange", "jus", "technosphere", "output", "reference product"),
 "p.pulpe": F("pressage d'orange", "pulpe", "technosphere", "output", "co-product"),
 "p.peau": F("pressage d'orange", "peau (déchet)", "technosphere", "output", "other", "waste"),
 "p.orange": F("pressage d'orange", "orange", "technosphere", "input"),
 "p.elec": F("pressage d'orange", "électricité", "technosphere", "input", nature="energy"),
 "b.bouteille": F("embouteillage du jus", "jus en bouteille", "technosphere", "output", "reference product"),
 "b.jus": F("embouteillage du jus", "jus", "technosphere", "input"),
 "b.elec": F("embouteillage du jus", "électricité", "technosphere", "input", nature="energy"),
}
d = {k: ins("BackgroundDatasets", external_id=k, name=n) for k, n in
     [("elec", "electricity, medium voltage"), ("lorry", "transport, lorry"), ("compost", "treatment of biowaste, composting"),
      ("hydro", "electricity, hydropower")]}
for fl, code in [("cc.CO2", "co2"), ("cb.CO2", "co2"), ("cc.N2O", "n2o"), ("cb.N2O", "n2o")]:
    ins("ElementaryFlowMappings", polariis_flow=f[fl], target_code=code)

S0 = ins("LibrarySystems", system_kind="canonical", label="réseau canonique")
S1 = ins("LibrarySystems", system_kind="variant", base_system=S0, label="oranges bio pour le jus")
S2 = ins("LibrarySystems", system_kind="variant", base_system=S0, label="oranges bio, pressage à l'électricité hydro")
conv = ins("Profils", label="[ProductionSystem = conventional] (hérité)"); bio = ins("Profils", label="[ProductionSystem = organic] (hérité)")
I = {"cc": ins("LibraryActivities", library=1, activity=A["culture d'orange conventionnelle"]),
     "cb": ins("LibraryActivities", library=1, activity=A["culture d'orange bio"]),
     "p1": ins("LibraryActivities", library=1, activity=A["pressage d'orange"], inherited_profile=conv),   # instance du canonique
     "p2": ins("LibraryActivities", library=1, activity=A["pressage d'orange"], inherited_profile=bio),    # instance de la variante
     "b": ins("LibraryActivities", library=1, activity=A["embouteillage du jus"])}
R = lambda inst, fl, val: ins("LibraryFlowResolutions", library_activity=I[inst], flow=f[fl], quantity=val)
for inst, pre in [("cc", "cc"), ("cb", "cb")]:
    R(inst, f"{pre}.orange", 1.0); R(inst, f"{pre}.transport", 0.05)
R("cc", "cc.CO2", 0.20); R("cc", "cc.N2O", 0.0005); R("cb", "cb.CO2", 0.15); R("cb", "cb.N2O", 0.0002)
for inst, orange in [("p1", 2.0), ("p2", 2.2)]:          # le rendement dépend du bio : deux instances
    R(inst, "p.jus", 1.0); R(inst, "p.pulpe", 0.3); R(inst, "p.peau", 0.2); R(inst, "p.orange", orange); R(inst, "p.elec", 0.05)
R("b", "b.bouteille", 1.0); R("b", "b.jus", 1.0); R("b", "b.elec", 0.02)
N = {}
for key, inst, fl in [("cc", "cc", "cc.orange"), ("cb", "cb", "cb.orange"), ("p1.jus", "p1", "p.jus"), ("p1.pulpe", "p1", "p.pulpe"),
                      ("p2.jus", "p2", "p.jus"), ("p2.pulpe", "p2", "p.pulpe"), ("b", "b", "b.bouteille")]:
    N[key] = ins("LibraryNodes", library_activity=I[inst], reference_flow=f[fl], brightway_code=f"N-{key}")
for inst in ("p1", "p2"):                                   # allocation massique faite par POLARIIS : jus 1 kg, pulpe 0,3 kg
    for fl in ("p.orange", "p.elec", "p.peau"):
        ins("LibraryAllocationShares", node=N[f"{inst}.jus"], flow=f[fl], share=1 / 1.3)
        ins("LibraryAllocationShares", node=N[f"{inst}.pulpe"], flow=f[fl], share=0.3 / 1.3)
L = lambda sy, inst, fl, **k: ins("LibraryLinks", library_activity=I[inst], system=sy, flow=f[fl], **k)
L(S0, "cc", "cc.transport", provider_dataset=d["lorry"]); L(S0, "cb", "cb.transport", provider_dataset=d["lorry"])
L(S0, "p1", "p.orange", provider_node=N["cc"]); L(S0, "p1", "p.elec", provider_dataset=d["elec"]); L(S0, "p1", "p.peau", provider_dataset=d["compost"])
L(S0, "b", "b.jus", provider_node=N["p1.jus"]); L(S0, "b", "b.elec", provider_dataset=d["elec"])
# la variante : l'instance bio du pressage a ses liens ; l'embouteillage remplace UN lien (jus -> jus de l'instance bio)
L(S1, "p2", "p.orange", provider_node=N["cb"]); L(S1, "p2", "p.elec", provider_dataset=d["elec"]); L(S1, "p2", "p.peau", provider_dataset=d["compost"])
L(S1, "b", "b.jus", provider_node=N["p2.jus"])
# une deuxième variante utilise la MÊME instance bio du pressage, avec un autre lien (électricité hydro) : ses liens
# diffèrent de ceux écrits dans la base (ceux de la variante 1), donc ils passent par son datapackage
L(S2, "p2", "p.orange", provider_node=N["cb"]); L(S2, "p2", "p.elec", provider_dataset=d["hydro"]); L(S2, "p2", "p.peau", provider_dataset=d["compost"])
L(S2, "b", "b.jus", provider_node=N["p2.jus"])
ins("LibraryDemands", system=S0, resolved_node=N["b"]); ins("LibraryDemands", system=S1, resolved_node=N["b"]); ins("LibraryDemands", system=S2, resolved_node=N["b"])

# ----------------------------------------------------------------------------- 2. le background et la biosphère (jouet)
bd.projects.set_current("polariis_poc_jouet_18-12")
bd.Database("bio-jouet").write({("bio-jouet", "co2"): {"name": "Carbon dioxide, fossil", "unit": "kilogram", "type": "emission"},
                                ("bio-jouet", "n2o"): {"name": "Dinitrogen monoxide", "unit": "kilogram", "type": "emission"}})
def bgp(code, name, unit, co2, prod=1):
    return {"name": name, "unit": unit, "reference product": name, "location": "CH", "type": "process",
            "exchanges": [{"input": ("bafu-jouet", code), "amount": prod, "type": "production"},
                          {"input": ("bio-jouet", "co2"), "amount": co2, "type": "biosphere"}]}
bd.Database("bafu-jouet").write({("bafu-jouet", "elec"): bgp("elec", "electricity, medium voltage", "kilowatt hour", 0.03),
                                 ("bafu-jouet", "lorry"): bgp("lorry", "transport, lorry", "ton kilometer", 0.12),
                                 ("bafu-jouet", "compost"): bgp("compost", "treatment of biowaste, composting", "kilogram", 0.05, prod=-1),
                                 ("bafu-jouet", "hydro"): bgp("hydro", "electricity, hydropower", "kilowatt hour", 0.004)})
METHOD = ("IPCC 2021 (jouet)", "climate change", "GWP100")
bd.Method(METHOD).write([(("bio-jouet", "co2"), 1.0), (("bio-jouet", "n2o"), 273.0)])

# ----------------------------------------------------------------------------- 3. l'export : la base Brightway de la librairie
LIBDB = "polariis-lib-1@run-1"
def links_of(system):
    """Liens effectifs d'un système : ceux du système, sinon ceux du canonique (une variante ne stocke que ses remplacements)."""
    rows = {(r[0], r[1]): r[2:] for r in q("SELECT library_activity, flow, provider_node, provider_dataset FROM LibraryLinks WHERE system = ?", S0)}
    if system != S0:
        rows.update({(r[0], r[1]): r[2:] for r in q("SELECT library_activity, flow, provider_node, provider_dataset FROM LibraryLinks WHERE system = ?", system)})
    return rows
def systems_using(inst):
    """Les systèmes où une instance a des liens (on le lit dans LibraryLinks : aucune colonne « système d'origine », Lou 18/12)."""
    return [x for (x,) in q("SELECT DISTINCT system FROM LibraryLinks WHERE library_activity = ? ORDER BY system", inst)]
def base_links(inst):
    """Les liens écrits dans la base Brightway pour une instance : ceux du canonique si elle y a des liens ; sinon ceux du
    premier système (plus petit identifiant) où elle en a. Tout autre système qui diffère passe par son datapackage."""
    systems = systems_using(inst)
    if not systems: return {}
    home = S0 if S0 in systems else systems[0]
    return {(inst, r[0]): r[1:] for r in q("SELECT flow, provider_node, provider_dataset FROM LibraryLinks WHERE library_activity = ? AND system = ?", inst, home)}
def own_instances(system):
    """Les instances propres à un système : elles y ont des liens et n'en ont aucun dans le canonique."""
    return {i for (i,) in q("SELECT DISTINCT library_activity FROM LibraryLinks WHERE system = ?", system) if S0 not in systems_using(i)}
def provider_key(pn, pd):
    if pn: return (LIBDB, q("SELECT brightway_code FROM LibraryNodes WHERE id = ?", pn)[0][0])
    return ("bafu-jouet", q("SELECT external_id FROM BackgroundDatasets WHERE id = ?", pd)[0][0])
def amounts(node):
    """Les quantités d'un nœud, déjà allouées : quantité du flux × part du nœud / quantité de l'output de référence du nœud."""
    inst, ref = q("SELECT library_activity, reference_flow FROM LibraryNodes WHERE id = ?", node)[0]
    act = q("SELECT activity FROM LibraryActivities WHERE id = ?", inst)[0][0]
    nnodes = q("SELECT COUNT(*) FROM LibraryNodes WHERE library_activity = ?", inst)[0][0]
    res = dict(q("SELECT flow, quantity FROM LibraryFlowResolutions WHERE library_activity = ?", inst))
    out = []
    for fl, dom, dirn, ftype, nature, shadow in q("SELECT id, flow_domain, flow_direction, flow_type, flow_nature, flow_shadow FROM Flows WHERE anchor_activity = ?", act):
        if ftype in ("reference product", "co-product") or shadow != "neither":
            continue                                   # outputs fonctionnels : ce sont les nœuds ; shadow flows : jamais exportés
        share = q("SELECT share FROM LibraryAllocationShares WHERE node = ? AND flow = ?", node, fl)
        share = share[0][0] if share else (1.0 if nnodes == 1 else None)
        assert share is not None, f"part manquante : nœud {node}, flux {fl}"
        amount = res[fl] * share / res[ref]
        kind = "biosphere" if dom == "biosphere" else ("waste" if nature == "waste" else "input")
        out.append((fl, kind, amount))
    return inst, out

data = {}
for node, code in q("SELECT id, brightway_code FROM LibraryNodes"):
    inst, rows = amounts(node)
    bl = base_links(inst)
    exch = [{"input": (LIBDB, code), "amount": 1.0, "type": "production"}]
    for fl, kind, amount in rows:
        if kind == "biosphere":
            exch.append({"input": ("bio-jouet", q("SELECT target_code FROM ElementaryFlowMappings WHERE polariis_flow = ?", fl)[0][0]), "amount": amount, "type": "biosphere"})
        else:                                          # un déchet va au traitement avec un signe négatif (règle C6)
            exch.append({"input": provider_key(*bl[(inst, fl)]), "amount": -amount if kind == "waste" else amount, "type": "technosphere", "polariis_flow": fl})
    data[(LIBDB, code)] = {"name": code, "unit": "kilogram", "type": "process", "exchanges": exch}
bd.Database(LIBDB).write(data)

# ----------------------------------------------------------------------------- 4. les variantes : un datapackage qui remplace des liens
node_id = {n: bd.get_node(database=LIBDB, code=c).id for n, c in q("SELECT id, brightway_code FROM LibraryNodes")}
def bw_id(key): return bd.get_node(database=key[0], code=key[1]).id
def cells(node, links):
    """Valeur de chaque case (provider, nœud) de la matrice dans un système : la SOMME de tous les échanges du nœud qui vont
    au même provider (deux inputs d'électricité liés au même jeu BAFU tombent dans la même case)."""
    inst, rows = amounts(node)
    c = {}
    for fl, kind, amount in rows:
        if kind == "biosphere": continue
        prov = bw_id(provider_key(*links[(inst, fl)]))
        c[prov] = c.get(prov, 0.0) + (-amount if kind == "waste" else amount)
    return c
def overlay(system):
    """Le datapackage d'un système. bw2calc REMPLACE la valeur d'une case présente dans un datapackage ajouté (il ne
    l'additionne pas) : pour chaque nœud dont les liens effectifs dans ce système diffèrent des liens écrits dans la base,
    on réécrit chaque case qui change avec sa valeur COMPLÈTE dans le système, et non le seul échange remplacé. Sinon, un
    autre échange qui tombe dans la même case est effacé sans message (piège vérifié : 0,003 au lieu de 0,023 dans
    polariis_brightway_poc_pieges_18-12.py). La comparaison se fait avec les liens écrits dans la base, pas avec ceux du
    canonique : une instance propre à deux variantes, avec des liens différents, est ainsi juste dans les deux."""
    var = links_of(system)
    idx, val, changed = [], [], set()
    for (inst,) in q("SELECT id FROM LibraryActivities ORDER BY id"):
        written = base_links(inst)
        if not written: continue
        effective = {k: var.get(k, v) for k, v in written.items()}
        if effective == written: continue
        for (node,) in q("SELECT id FROM LibraryNodes WHERE library_activity = ?", inst):
            old, new = cells(node, written), cells(node, effective)
            for prov in sorted(set(old) | set(new)):
                if old.get(prov, 0.0) != new.get(prov, 0.0):
                    idx.append((prov, node_id[node])); val.append(new.get(prov, 0.0)); changed.add(node)
    dp = bwp.create_datapackage(sequential=True)
    dp.add_persistent_vector(matrix="technosphere_matrix", indices_array=np.array(idx, dtype=bwp.INDICES_DTYPE),
                             data_array=np.array(val), flip_array=np.ones(len(val), dtype=bool), name=f"systeme-{system}")
    return [dp], changed
def downstream(system, start):
    """Les nœuds en aval (consommateurs directs ou indirects) des nœuds de départ, en suivant les liens effectifs du système."""
    consumers = {}
    for (inst, fl), (pn, pd) in links_of(system).items():
        if pn:
            for (c,) in q("SELECT id FROM LibraryNodes WHERE library_activity = ?", inst):
                consumers.setdefault(pn, set()).add(c)
    seen, todo = set(start), list(start)
    while todo:
        for c in consumers.get(todo.pop(), ()):
            if c not in seen: seen.add(c); todo.append(c)
    return seen

# ----------------------------------------------------------------------------- 5. calculer R1 et R2 de tous les nœuds, par système
nodes = list(bd.Database(LIBDB))
fu, objs, _ = bd.prepare_lca_inputs(demand={n: 1 for n in nodes}, method=METHOD, remapping=False)
def members(system):
    """Les nœuds d'un système. Toute UF intermédiaire est mise à disposition (Lou, 05/10) : le canonique a tous les nœuds
    des instances qui ont des liens canoniques ; une variante a, en plus, ceux de ses instances propres."""
    canon = {i for (i,) in q("SELECT DISTINCT library_activity FROM LibraryLinks WHERE system = ?", S0)}
    insts = canon if system == S0 else canon | own_instances(system)
    return {n for n, inst in q("SELECT id, library_activity FROM LibraryNodes") if inst in insts}
for system in (S0, S1, S2):
    if system == S0:
        dobjs, keep = objs, None
    else:                                              # une variante ne stocke que ses instances propres et les nœuds
        dps, changed = overlay(system)                 # en aval d'un lien remplacé (critère structurel, pas une
        dobjs = objs + dps                             # comparaison de valeurs, fragile sur une vraie base)
        own = {n for n, inst in q("SELECT id, library_activity FROM LibraryNodes") if inst in own_instances(system)}
        keep = own | downstream(system, changed | own)
    demands = {str(n.id): {n.id: 1} for n in nodes}
    ml = bc.FastScoresOnlyMultiLCA(demands=demands, method_config={"impact_categories": [METHOD]}, data_objs=dobjs, direction="adjoint")
    next(ml)
    lca = bc.LCA({nodes[0].id: 1}, data_objs=dobjs); lca.lci(); lca.lcia()          # pour R2 : C·B colonne par colonne
    direct = np.asarray((lca.characterization_matrix @ lca.biosphere_matrix).sum(axis=0)).ravel()
    # R2 se divise par l'échange de PRODUCTION du nœud (1, puisque tout est écrit par unité d'output de référence), pas par
    # la diagonale de la matrice : si un nœud consomme son propre produit (pertes d'un réseau), la diagonale vaut 1 - pertes
    # et R2 serait faux (piège vérifié : 0,021053 au lieu de 0,02 dans polariis_brightway_poc_pieges_18-12.py).
    production = {node_id[n]: data[(LIBDB, c)]["exchanges"][0]["amount"] for n, c in q("SELECT id, brightway_code FROM LibraryNodes")}
    for n, nid in node_id.items():
        if n not in members(system): continue
        r1 = float(ml.scores.sel(processes=str(nid)).values.ravel()[0])
        r2 = float(direct[lca.dicts.activity[nid]] / production[nid])
        if keep is not None and n not in keep: continue
        ins("NodeImpactResults", system=system, node=n, indicator="GWP100", statistic="deterministic", cumulated=r1, direct=r2)

# ----------------------------------------------------------------------------- 6. vérifications
code = dict(q("SELECT id, brightway_code FROM LibraryNodes"))
print("Résultats (système, nœud, R1, R2) — une variante ne stocke que ses instances propres et les nœuds en aval d'un lien remplacé :")
for s, n, r1, r2 in q("SELECT system, node, cumulated, direct FROM NodeImpactResults ORDER BY system, node"):
    print(f"   {'canonique ' if s == S0 else ('variante 1' if s == S1 else 'variante 2')}  {code[n]:12s}  R1 = {r1:.6f}   R2 = {r2:.6f}")
def r1(system, n):
    v = q("SELECT cumulated FROM NodeImpactResults WHERE system = ? AND node = ?", system, n)
    return v[0][0] if v else q("SELECT cumulated FROM NodeImpactResults WHERE system = ? AND node = ?", S0, n)[0][0]   # repli sur le canonique
bg = {"elec": 0.03, "lorry": 0.12, "compost": -0.05, "hydro": 0.004}     # R1 des providers du background (compost : production -1)
for system in (S0, S1, S2):                                    # identité R1 = R2 + Σ quantité × R1(provider)
    links = links_of(system)
    for n in members(system):
        inst, rows = amounts(n)
        total = q("SELECT direct FROM NodeImpactResults WHERE node = ? AND system IN (?, ?) ORDER BY system = ? DESC", n, system, S0, system)[0][0]
        for fl, kind, amount in rows:
            if kind == "biosphere": continue
            pn, pd = links[(inst, fl)]
            sign = -1 if kind == "waste" else 1
            total += sign * amount * (r1(system, pn) if pn else bg[q("SELECT external_id FROM BackgroundDatasets WHERE id = ?", pd)[0][0]])
        assert abs(total - r1(system, n)) < 1e-9, (system, code[n], total, r1(system, n))
print("Identité R1 = R2 + Σ quantité × R1(provider) : vérifiée dans les trois systèmes ✓")
assert abs(r1(S0, N["p1.jus"]) - r1(S0, N["p1.pulpe"])) < 1e-12
print("Allocation massique : le jus et la pulpe ont le même impact par kg ✓", round(r1(S0, N["p1.jus"]), 6))
print("Embouteillage : canonique", round(r1(S0, N["b"]), 6), "| variante 1, oranges bio", round(r1(S1, N["b"]), 6),
      "| variante 2, oranges bio + hydro", round(r1(S2, N["b"]), 6))

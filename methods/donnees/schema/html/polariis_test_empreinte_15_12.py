# -*- coding: utf-8 -*-
"""Réutiliser une activité spécifiée au lieu de la recréer.
Règle de Lou (15/12) : deux activités spécifiées identiques en tout ne doivent pas exister ; la filiation compte.
Réalisation proposée par Claude, non tranchée : une empreinte du CONTENU (sans le parent), et l'unicité sur
(projet, parent, empreinte). Version 2, après les remarques de Lou du 15/12 au soir."""
import copy, hashlib, json, sqlite3

# 1. Ce qui fait le CONTENU d'une activité (le modèle ACV), comparé.
ACT_CONTENT = ["profilAction", "location", "temporal_representativity", "activity_form", "activity_type", "market_scope"]
FLOW_CONTENT = ["profil", "flow_nature", "flow_domain", "flow_direction", "flow_role", "flow_type", "flow_shadow",
                "multiplicity", "provider_action_profile", "provider_temporal", "provider_location",
                "preferred_allocation_method", "is_external_substituting_input"]
# 2. La filiation : comparée à part (colonne activity_parent dans la clé d'unicité).
# 3. Le nom (activity_label, flow_name) : CALCULÉ depuis le contenu (identifiants.md) ; jamais saisi, donc pas comparé.
# 4. La documentation (description, inclusions, exclusions, hypothèses, notes) et la gouvernance
#    (auteur, statut, dates, projet, run) : pas comparées.

def canon_profile(p):
    return None if p is None else " ; ".join(sorted(c.strip() for c in p.split(";")))

def flow_signature(f):
    """Ce qui désigne un flux À L'INTÉRIEUR de son activité, sans son identifiant : direction et profil."""
    return f"{f['flow_direction']}:{canon_profile(f['profil'])}"

def fingerprint(act):
    by_id = {f["id"]: f for f in act["flows"]}
    a = {k: act.get(k) for k in ACT_CONTENT}
    a["profilAction"] = canon_profile(a["profilAction"]); a["location"] = canon_profile(a["location"])
    flows = []
    for f in act["flows"]:
        g = {k: f.get(k) for k in FLOW_CONTENT}
        for k in ("profil", "provider_action_profile", "provider_location"):
            g[k] = canon_profile(g[k])
        eq = f.get("equation")
        if eq:   # texte de l'équation + ses liaisons ; une liaison vers un flux se lit par la signature de ce flux
            g["equation"] = (" ".join(eq["text"].split()),
                             tuple(sorted((t, flow_signature(by_id[v]) if isinstance(v, int) else v) for t, v in eq["bindings"].items())))
        so = f.get("substituting_output")
        g["substituting_output"] = flow_signature(by_id[so]) if so else None
        flows.append(json.dumps(g, sort_keys=True, ensure_ascii=False))
    a["flows"] = sorted(flows)
    return hashlib.sha256(json.dumps(a, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]

def label(act):
    """Le nom calculé, au format du template : ACT_{ACTION}_{PROFIL}_{GEO}_{TEMPO} (simplifié)."""
    out = next(f for f in act["flows"] if f["flow_type"] == "reference product")
    tok = lambda p: "_".join(c.split("=")[1].strip(" ]") for c in canon_profile(p).split(" ; "))
    return f"ACT_{tok(act['profilAction'])}_{tok(out['profil'])}_{tok(act['location'])}_{act['temporal_representativity']}"

def pressage():
    return dict(activity_parent="GEN-12", activity_description="", main_assumptions="", assessor=None,
        profilAction="[FoodProcessing = Pressing]", location="[Location = CA-QC]", temporal_representativity="2025",
        activity_form="main", activity_type="transformation", market_scope=None,
        flows=[dict(id=7, profil="[FoodProduct = Orange] ; [FoodForm = Juice] ; [ProductionSystem = conventional]", flow_direction="output",
                    flow_type="reference product", flow_nature="Material", flow_domain="technosphere", flow_role="target", flow_shadow="neither", multiplicity=False),
               dict(id=8, profil="[FoodProduct = Orange] ; [FoodForm = Pulp]", flow_direction="output", flow_type="co-product",
                    flow_nature="Material", flow_domain="technosphere", flow_role="none", flow_shadow="neither", multiplicity=False,
                    equation={"text": "t1 * PULP_RATIO", "bindings": {"t1": 7, "PULP_RATIO": "PULP_RATIO"}}),
               dict(id=9, profil="[FoodProduct = Orange] ; [FoodForm = Raw] ; [ProductionSystem = conventional]", flow_direction="input",
                    flow_type="other", flow_nature="Material", flow_domain="technosphere", flow_role="target", flow_shadow="neither", multiplicity=False,
                    equation={"text": "t1 / (1 - LOSS_PRESSING)", "bindings": {"t1": 7, "LOSS_PRESSING": "LOSS_PRESSING"}}),
               dict(id=10, profil="[Energy = Electricity]", flow_direction="input", flow_type="other", flow_nature="energy",
                    flow_domain="technosphere", flow_role="context", flow_shadow="neither", multiplicity=False,
                    equation={"text": "t1 * ELEC_PRESSING", "bindings": {"t1": 7, "ELEC_PRESSING": "ELEC_PRESSING"}})])

ref = pressage(); FP = fingerprint(ref)
def var(f):
    x = copy.deepcopy(ref); f(x); return x
def renumber(x):          # les mêmes flux, stockés sous d'autres identifiants (une autre ligne de Flows)
    m = {7: 107, 8: 108, 9: 109, 10: 110}
    for f in x["flows"]:
        f["id"] = m[f["id"]]
        if f.get("equation"): f["equation"]["bindings"] = {t: m.get(v, v) if isinstance(v, int) else v for t, v in f["equation"]["bindings"].items()}

def c3(x): x["flows"][3]["equation"]["text"] = "t1 * ELEC_PRESSING * 1.3"
def c4(x): renumber(x)
def c5(x): x["flows"].reverse()
def c6(x):
    for f in x["flows"]: f["profil"] = f["profil"].replace("conventional", "organic")
def c7(x): x["flows"][0]["profil"] = "[ProductionSystem = conventional] ; [FoodProduct = Orange] ; [FoodForm = Juice]"
def c10(x): x["flows"][3]["equation"]["bindings"]["t1"] = 9      # même formule, mais liée à l'orange crue au lieu du jus

cas = [
 ("C1", "le run de B spécifie la même gen avec les mêmes clauses que le run de A", pressage(), "même"),
 ("C2", "seule la description diffère (le nom, lui, est calculé : il est forcément le même)", var(lambda x: x.update(activity_description="usine de Laval")), "même"),
 ("C3", "l'électricité suit une autre formule", var(c3), "autre"),
 ("C4", "les mêmes flux et formules, rangés sous d'autres identifiants dans Flows et Equation", var(c4), "même"),
 ("C5", "les mêmes flux, lus dans un autre ordre", var(c5), "même"),
 ("C6", "oranges bio", var(c6), "autre"),
 ("C7", "les mêmes clauses de profil, dans un autre ordre", var(c7), "même"),
 ("C9", "deux usines qui n'ont que des valeurs de paramètres différentes (ELEC_PRESSING = 0,05 ou 0,08 kWh/kg)", pressage(), "même"),
 ("C10", "la même formule, mais posée sur un autre flux (liée à l'orange crue au lieu du jus)", var(c10), "autre"),
]
print("Empreinte de l'activité de A :", FP, "| nom calculé :", label(ref))
for code, txt, act, att in cas:
    got = "même" if fingerprint(act) == FP else "autre"
    assert got == att, (code, got)
    print(f"{code} ✓ {txt} : {got} empreinte" + (f" ; nom calculé {label(act)}" if code in ('C2', 'C6') else ""))
print("   (C9 : les valeurs vivent dans ParameterValues, avec leur source ; elles ne font pas partie de l'activité)")

# --- dans la base
db = sqlite3.connect(":memory:"); db.execute("PRAGMA foreign_keys = ON")
db.executescript('''
CREATE TABLE Projects (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE Libraries (id INTEGER PRIMARY KEY, name TEXT, project INTEGER REFERENCES Projects(id));
CREATE TABLE Runs (id INTEGER PRIMARY KEY, library INTEGER REFERENCES Libraries(id));
CREATE TABLE Activities (id INTEGER PRIMARY KEY, label TEXT, project INTEGER REFERENCES Projects(id),
    activity_parent TEXT, created_by_run INTEGER REFERENCES Runs(id), content_fingerprint TEXT);
CREATE TABLE LibraryActivities (library INTEGER REFERENCES Libraries(id), activity INTEGER REFERENCES Activities(id) ON DELETE RESTRICT,
    UNIQUE (library, activity));
''')
db.execute("INSERT INTO Projects VALUES (1, 'POLARIIS commun'), (2, 'Projet confidentiel')")
db.execute("INSERT INTO Libraries VALUES (1, 'A', 1), (2, 'B', 1), (3, 'C', 2)")
db.execute("INSERT INTO Runs VALUES (10, 1), (20, 2), (30, 3)")
ins = lambda lab, proj, parent, run, fp: db.execute("INSERT INTO Activities (label, project, activity_parent, created_by_run, content_fingerprint) VALUES (?,?,?,?,?)", (lab, proj, parent, run, fp)).lastrowid

# Le piège des parents vides : une unicité simple sur (project, activity_parent, content_fingerprint) laisse passer
# deux activités identiques SANS parent, parce que SQL considère deux NULL comme différents.
db.execute("CREATE UNIQUE INDEX naive ON Activities (project, activity_parent, content_fingerprint)")
ins("sans parent 1", 1, None, None, FP); ins("sans parent 2", 1, None, None, FP)
print("\nUnicité simple, deux activités identiques sans parent :", db.execute("SELECT COUNT(*) FROM Activities WHERE activity_parent IS NULL").fetchone()[0], "lignes acceptées — le piège")
db.execute("DELETE FROM Activities"); db.execute("DROP INDEX naive")
db.execute("CREATE UNIQUE INDEX uq_spec ON Activities (project, COALESCE(activity_parent, '-'), content_fingerprint)")
ins("sans parent 1", 1, None, None, FP)
try:
    ins("sans parent 2", 1, None, None, FP); print("Avec COALESCE : ACCEPTÉ — problème")
except sqlite3.IntegrityError:
    print("Avec un index qui remplace le parent vide par une valeur fixe : refusé ✓")
db.execute("DELETE FROM Activities")

def specifier(run, project, visibles, parent, act):
    fp = fingerprint(act)
    q = "SELECT id FROM Activities WHERE content_fingerprint = ? AND COALESCE(activity_parent,'-') = COALESCE(?,'-') AND project IN (%s)" % ",".join("?" * len(visibles))
    row = db.execute(q, (fp, parent, *visibles)).fetchone()
    return (row[0], "réutilisée") if row else (ins(label(act), project, parent, run, fp), "créée")

a, s1 = specifier(10, 1, [1], "GEN-12", pressage()); db.execute("INSERT INTO LibraryActivities VALUES (1, ?)", (a,))
b, s2 = specifier(20, 1, [1], "GEN-12", pressage()); db.execute("INSERT INTO LibraryActivities VALUES (2, ?)", (b,))
c, s3 = specifier(30, 2, [2, 1], "GEN-12", pressage()); db.execute("INSERT INTO LibraryActivities VALUES (3, ?)", (c,))
d, s4 = specifier(20, 1, [1], "GEN-12-PLUS-3", pressage())     # même contenu, autre parent : la filiation compte
print(f"\nA crée l'activité {a} ({s1}) ; B la retrouve ({b}, {s2}) ; C, dans un projet qui lit le commun, aussi ({c}, {s3}).")
print(f"Même contenu, autre parent (une gen+) : activité {d} {s4} (la filiation compte, règle de Lou).")
e, _ = specifier(20, 1, [1], None, pressage())                  # et une troisième, écrite sans parent
print("Jumelles de contenu, issues de parents différents (lues par une requête, rien de stocké) :",
      db.execute("""SELECT content_fingerprint, GROUP_CONCAT(id || ' (parent ' || COALESCE(activity_parent,'aucun') || ')', ', ')
                    FROM Activities GROUP BY project, content_fingerprint HAVING COUNT(*) > 1""").fetchall())
try:
    db.execute("DELETE FROM Activities WHERE id = ?", (a,)); print("Suppression d'une activité utilisée : ACCEPTÉE — problème")
except sqlite3.IntegrityError:
    print("Suppression d'une activité qu'une librairie utilise : refusée ✓")

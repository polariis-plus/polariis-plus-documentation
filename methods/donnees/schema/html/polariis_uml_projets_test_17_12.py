# -*- coding: utf-8 -*-
"""Teste dans SQLite les tables proposées pour les projets (polariis_uml_projets_spec_17_12.py).
Les tables de contenu (Modalities, Activities, Flows) sont simplifiées, avec une colonne `project` sur chaque ligne
et une table d'historique, comme celle que django-simple-history générerait. Une horloge entière remplace les dates.
Chaque cas affiche OK ou ÉCHEC ; le script s'arrête au premier échec."""
import re, sqlite3
from polariis_uml_projets_spec_17_12 import T, EXISTING

db = sqlite3.connect(":memory:"); db.row_factory = sqlite3.Row; db.execute("PRAGMA foreign_keys = ON")
def sqltype(t):
    m = re.match(r"FK (\w+)", t)
    if m: return f'INTEGER REFERENCES "{m.group(1)}"(id)'
    m = re.match(r"choice \[(.*)\]", t)
    if m: return "TEXT CHECK (val IN (" + ", ".join("'" + o.strip() + "'" for o in m.group(1).split("|")) + "))"
    return {"string": "TEXT", "number": "REAL", "int": "INTEGER", "boolean": "INTEGER", "date": "TEXT", "datetime": "INTEGER"}[t]

for n in sorted(EXISTING - {"Activities", "Flows"}):
    db.execute(f'CREATE TABLE "{n}" (id INTEGER PRIMARY KEY, label TEXT)')
VERSIONED = {
  "Modalities": "project INTEGER NOT NULL REFERENCES Projects(id), name TEXT NOT NULL, parent INTEGER REFERENCES Modalities(id), status TEXT NOT NULL DEFAULT 'active'",
  "Activities": "project INTEGER NOT NULL REFERENCES Projects(id), label TEXT NOT NULL, equation TEXT, copied_from INTEGER REFERENCES Activities(id), copied_at INTEGER, status TEXT NOT NULL DEFAULT 'active'",
  "Flows": "project INTEGER NOT NULL REFERENCES Projects(id), activity INTEGER NOT NULL REFERENCES Activities(id), name TEXT NOT NULL, provider INTEGER REFERENCES Activities(id), modality INTEGER REFERENCES Modalities(id), status TEXT NOT NULL DEFAULT 'active'",
}
order = ["Projects", "ProjectMembers", "ProjectReleases", "ProjectDependencies", "PushRequests", "PushItems", "ChangeLog", "RunInputs", "RefusedChanges"]
spec = {t["name"]: t for t in T}
for n in order:
    t = spec[n]; cols = ["id INTEGER PRIMARY KEY"]
    for x in t["cols"]:
        cols.append(f'"{x["name"]}" ' + sqltype(x["typ"]).replace("val IN", f'"{x["name"]}" IN') + (" NOT NULL" if x["req"] else ""))
    for u in t["unique"]: cols.append("UNIQUE (" + ", ".join(f'"{k}"' for k in u) + ")")
    db.execute(f'CREATE TABLE "{n}" (' + ", ".join(cols) + ")")
for n, cols in VERSIONED.items():
    db.execute(f"CREATE TABLE {n} (id INTEGER PRIMARY KEY, {cols})")
# tables d'historique (ce que génère django-simple-history) : pour le contenu et pour ProjectDependencies
for n in list(VERSIONED) + ["ProjectDependencies"]:
    cols = [r[1] for r in db.execute(f'PRAGMA table_info("{n}")')]
    db.execute(f'CREATE TABLE "{n}_history" (hid INTEGER PRIMARY KEY, ' + ", ".join(f'"{c}"' for c in cols) + ", history_date INTEGER, history_type TEXT, history_user INTEGER)")
print("schéma créé :", len(order), "tables proposées, 3 tables de contenu simulées, 4 tables d'historique")

now = 0
def tick():
    global now; now += 1; return now
def row(table, i): return dict(db.execute(f'SELECT * FROM "{table}" WHERE id=?', (i,)).fetchone())
def ins(table, **kw):
    return db.execute(f'INSERT INTO "{table}" (' + ",".join(f'"{k}"' for k in kw) + ") VALUES (" + ",".join("?" * len(kw)) + ")", list(kw.values())).lastrowid
CT = {n: ins("ContentTypes", label=n) for n in VERSIONED}
def history(table, i, kind, user):
    r = row(table, i)
    db.execute(f'INSERT INTO "{table}_history" (' + ",".join(f'"{k}"' for k in r) + ",history_date,history_type,history_user) VALUES (" + ",".join("?" * (len(r) + 3)) + ")",
               list(r.values()) + [now, kind, user])
def save(table, user, i=None, change=None, log_project=None, push=None, level=None, **kw):
    """Crée ou modifie une ligne versionnée, écrit son historique et, pour le contenu, une ligne de ChangeLog."""
    tick()
    if i is None:
        i = ins(table, **kw); history(table, i, "+", user); kind = change or "add"
    else:
        db.execute(f'UPDATE "{table}" SET ' + ",".join(f'"{k}"=?' for k in kw) + " WHERE id=?", list(kw.values()) + [i]); history(table, i, "~", user); kind = change or "modify"
    if table in VERSIONED:
        ins("ChangeLog", project=log_project or row(table, i)["project"], content_type=CT[table], object_pk=i, change_type=kind,
            level=level, changed_by=user, changed_at=now, push=push)
    return i
def as_of(table, t):
    q = f'''SELECT * FROM "{table}_history" h WHERE history_date <= ? AND hid = (SELECT max(hid) FROM "{table}_history" h2 WHERE h2.id = h.id AND h2.history_date <= ?) AND history_type != '-' '''
    return {r["id"]: dict(r) for r in db.execute(q, (t, t))}
def live(table): return {r["id"]: dict(r) for r in db.execute(f'SELECT * FROM "{table}"')}

def pending_pushed(P):
    """Objets d'un push accepté vers P, pas encore sortis en release : le projet les voit déjà."""
    q = '''SELECT pi.content_type, pi.object_pk FROM PushItems pi JOIN PushRequests pr ON pr.id = pi.push
           WHERE pr.to_project = ? AND pi.decision IN ('accept_alongside', 'modify_original') AND pi.release IS NULL'''
    return {(r[0], r[1]) for r in db.execute(q, (P,))}
def visible(P, t=None):
    """Ce que voit le projet P : ses lignes (à l'instant t, ou en direct), plus ce que lui montrent ses dépendances."""
    out = {n: {} for n in VERSIONED}
    for n in VERSIONED:
        src = live(n) if t is None else as_of(n, t)
        out[n].update({i: r for i, r in src.items() if r["project"] == P and r["status"] not in ("deleted", "archived")})
    if t is None:
        for ct, pk in pending_pushed(P):
            n = [k for k, v in CT.items() if v == ct][0]; r = row(n, pk)
            if r["status"] not in ("deleted", "archived"): out[n][pk] = r
    deps = live("ProjectDependencies") if t is None else as_of("ProjectDependencies", t)
    for d in deps.values():
        if d["project"] != P: continue
        if d["mode"] == "release": sub = visible(d["depends_on"], row("ProjectReleases", d["accepted_release"])["released_at"])
        elif d["mode"] == "live": sub = visible(d["depends_on"], t)
        else: sub = visible(d["depends_on"], d["pinned_at"])
        for n in VERSIONED:
            for i, r in sub[n].items(): out[n].setdefault(i, r)   # ce qui est à P passe avant
    return out
def names(view, table="Modalities"): return sorted(r.get("name") or r.get("label") for r in view[table].values())

LEVEL_ORDER = ["patch", "minor", "major"]
def release(P, user, label=None, kind="release"):
    """L'admin sort une release : les objets acceptés changent de projet, les changements en attente y sont rattachés."""
    t = tick()
    pend = pending_pushed(P)
    for ct, pk in pend:
        n = [k for k, v in CT.items() if v == ct][0]
        item = db.execute("SELECT * FROM PushItems WHERE content_type=? AND object_pk=? ORDER BY id DESC", (ct, pk)).fetchone()
        if item["decision"] == "accept_alongside":
            db.execute(f'UPDATE "{n}" SET project=? WHERE id=?', (P, pk)); history(n, pk, "~", user)
        elif item["decision"] == "modify_original":          # la copie : références reportées sur l'original, copie archivée
            orig = row(n, pk)["copied_from"]
            for f in db.execute("SELECT id FROM Flows WHERE provider=?", (pk,)).fetchall():
                db.execute("UPDATE Flows SET provider=? WHERE id=?", (orig, f[0])); history("Flows", f[0], "~", user)
            db.execute(f'UPDATE "{n}" SET status=? WHERE id=?', ("archived", pk)); history(n, pk, "~", user)
    levels = [r[0] for r in db.execute("SELECT level FROM ChangeLog WHERE project=? AND release IS NULL AND level IS NOT NULL", (P,))]
    lvl = max(levels, key=LEVEL_ORDER.index) if levels else "patch"
    prev = db.execute("SELECT major, minor, patch FROM ProjectReleases WHERE project=? AND kind='release' ORDER BY released_at DESC LIMIT 1", (P,)).fetchone()
    if not prev: ma, mi, pa = 1, 0, 0                       # première release : 1.0
    else:
        ma, mi, pa = prev["major"], prev["minor"], prev["patch"]
        ma, mi, pa = (ma + 1, 0, 0) if lvl == "major" else (ma, mi + 1, 0) if lvl == "minor" else (ma, mi, pa + 1)
    rid = ins("ProjectReleases", project=P, major=ma, minor=mi, patch=pa, label=label, kind=kind, released_at=t, released_by=user, level=lvl)
    for ct, pk in pend:
        db.execute("UPDATE PushItems SET release=? WHERE content_type=? AND object_pk=? AND release IS NULL", (rid, ct, pk))
    db.execute("UPDATE ChangeLog SET release=? WHERE (project=? OR push IN (SELECT id FROM PushRequests WHERE to_project=?)) AND release IS NULL", (rid, P, P))
    if kind == "release":   # les sous-projets suivent la dernière release
        for d in db.execute("SELECT pd.id FROM ProjectDependencies pd JOIN Projects p ON p.id = pd.project WHERE pd.depends_on=? AND pd.mode='release' AND p.parent=?", (P, P)).fetchall():
            db.execute("UPDATE ProjectDependencies SET accepted_release=? WHERE id=?", (rid, d[0])); history("ProjectDependencies", d[0], "~", user)
    return rid
def vname(rid): r = row("ProjectReleases", rid); return f'{r["major"]}.{r["minor"]}' + (f'.{r["patch"]}' if r["patch"] else "")

ok_count = 0
def check(label, cond):
    global ok_count
    print(("OK     " if cond else "ÉCHEC  ") + label)
    if not cond: raise SystemExit(1)
    ok_count += 1

# ------------------------------------------------------------------ mise en place
lou = ins("Users", label="Lou"); michel = ins("Users", label="Michel"); ed = ins("Users", label="éditrice Food")
def project(name, kind, parent=None, vis="closed"):
    return ins("Projects", name=name, kind=kind, parent=parent, visibility=vis, status="active", created_by=lou, created_at=tick())
SUPER = project("Super projet", "super", vis="open")
POL = project("POLARIIS", "project", vis="open"); AGR = project("Agropur", "project")
FOOD = project("Food", "subproject", POL); TRANS = project("Transport", "subproject", POL)
ins("ProjectMembers", project=POL, user=lou, role="owner"); ins("ProjectMembers", project=AGR, user=michel, role="owner")
ins("ProjectMembers", project=FOOD, user=ed, role="editor")
try:
    ins("ProjectMembers", project=POL, user=ed, role="admin"); check("rôle « admin » refusé", False)
except sqlite3.IntegrityError: check("rôle « admin » refusé par la liste des cinq rôles", True)

kg = save("Modalities", lou, project=SUPER, name="kg (consensuel)")
dairy_root = save("Modalities", lou, project=POL, name="FoodProduct")
milk = save("Modalities", lou, project=POL, name="Milk", parent=dairy_root)
elec = save("Activities", lou, project=POL, label="Électricité QC", equation="e = 1")
press = save("Activities", lou, project=POL, label="Pressage", equation="jus = 0.6 * orange")
r10 = release(SUPER, lou)
for p in (POL, AGR):
    save("ProjectDependencies", lou, project=p, depends_on=SUPER, mode="release", accepted_release=r10)
r_pol1 = release(POL, lou)   # 1.0
for sp in (FOOD, TRANS):
    save("ProjectDependencies", lou, project=sp, depends_on=POL, mode="release", accepted_release=r_pol1)
dep_agr = save("ProjectDependencies", michel, project=AGR, depends_on=POL, mode="release", accepted_release=r_pol1, accepted_by=michel, accepted_at=now)
check("tout le monde voit le consensuel du super projet", all("kg (consensuel)" in names(visible(p)) for p in (POL, AGR, FOOD, TRANS)))

# ------------------------------------------------------------------ T1 ajout local
lait2 = save("Modalities", ed, project=FOOD, name="Lait 2 %", parent=milk, level="minor")
check("T1  « Lait 2 % » ajouté par Food : Food le voit", "Lait 2 %" in names(visible(FOOD)))
check("T1  Transport, sous-projet frère, ne le voit pas", "Lait 2 %" not in names(visible(TRANS)))
check("T1  POLARIIS ne le voit pas", "Lait 2 %" not in names(visible(POL)))

# ------------------------------------------------------------------ T2 push accepté, avant la release
push1 = ins("PushRequests", from_project=FOOD, to_project=POL, status="open", created_by=ed, created_at=tick())
ins("PushItems", push=push1, content_type=CT["Modalities"], object_pk=lait2, proposal="add", decision="pending")
db.execute("UPDATE PushItems SET decision='accept_alongside' WHERE push=?", (push1,))
db.execute("UPDATE PushRequests SET status='decided', decided_by=?, decided_at=? WHERE id=?", (lou, tick(), push1))
ins("ChangeLog", project=POL, content_type=CT["Modalities"], object_pk=lait2, change_type="add", level="minor", changed_by=lou, changed_at=now, push=push1)
check("T2  push accepté : POLARIIS le voit déjà", "Lait 2 %" in names(visible(POL)))
check("T2  Transport ne le voit toujours pas", "Lait 2 %" not in names(visible(TRANS)))
check("T2  Food le voit toujours", "Lait 2 %" in names(visible(FOOD)))

# ------------------------------------------------------------------ T3 release
r_pol2 = release(POL, lou)
check(f"T3  release {vname(r_pol2)} : Transport voit « Lait 2 % »", "Lait 2 %" in names(visible(TRANS)))
check("T3  même identifiant qu'à sa création dans Food", lait2 in visible(TRANS)["Modalities"] and row("Modalities", lait2)["project"] == POL)
check("T3  Food le voit encore, une seule fois (plus comme ligne à lui, mais par la release)", names(visible(FOOD)).count("Lait 2 %") == 1)
check("T3  Agropur, épinglé sur 1.0, ne le voit pas", "Lait 2 %" not in names(visible(AGR)))
check("T3  le numéro vient du plus gros changement (un ajout classé mineur → 1.1)", vname(r_pol2) == "1.1")

# ------------------------------------------------------------------ T4 Agropur accepte la release, tout ou rien
save("ProjectDependencies", michel, i=dep_agr, accepted_release=r_pol2, accepted_by=michel, accepted_at=now)
check("T4  Agropur accepte 1.1 en entier : il voit « Lait 2 % »", "Lait 2 %" in names(visible(AGR)))

# ------------------------------------------------------------------ T5 changement après la release
save("Activities", lou, i=press, equation="jus = 0.65 * orange", level="patch")
check("T5  POLARIIS voit la nouvelle équation tout de suite", visible(POL)["Activities"][press]["equation"] == "jus = 0.65 * orange")
check("T5  Food et Agropur gardent celle de la release 1.1", all(visible(p)["Activities"][press]["equation"] == "jus = 0.6 * orange" for p in (FOOD, AGR)))
check("T5  l'algorithme qui lit POLARIIS 1.1 lit l'ancienne", visible(POL, row("ProjectReleases", r_pol2)["released_at"])["Activities"][press]["equation"] == "jus = 0.6 * orange")

# ------------------------------------------------------------------ T6 couche d'ajouts
f_agr = save("Flows", michel, project=AGR, activity=press, name="eau de lavage (ajout Agropur)")
check("T6  Agropur voit le Pressage de POLARIIS avec son flux ajouté", f_agr in visible(AGR)["Flows"] and visible(AGR)["Flows"][f_agr]["activity"] == press)
check("T6  POLARIIS ne voit pas le flux d'Agropur", f_agr not in visible(POL)["Flows"])

# ------------------------------------------------------------------ T7 copie liée et original qui change
t_copy = row("ProjectReleases", r_pol2)["released_at"]
press_agr = save("Activities", michel, project=AGR, label="Pressage (copie Agropur)", equation="jus = 0.7 * orange", copied_from=press, copied_at=t_copy)
r_pol3 = release(POL, lou)  # contient l'équation 0.65
origin_changed = any(h["history_date"] > t_copy for h in db.execute("SELECT history_date FROM Activities_history WHERE id=?", (press,)))
check("T7  l'original a changé depuis la copie : on le détecte par copied_at et l'historique", origin_changed)

# ------------------------------------------------------------------ T8 sandbox figée
dep_food = db.execute("SELECT id FROM ProjectDependencies WHERE project=? AND depends_on=?", (FOOD, POL)).fetchone()[0]
SAND = project("Essai Food", "sandbox", FOOD)
save("ProjectDependencies", ed, project=SAND, depends_on=FOOD, mode="pinned", pinned_at=now)
creme = save("Modalities", ed, project=FOOD, name="Crème")
yaourt = save("Modalities", ed, project=SAND, name="Yaourt (essai)")
check("T8  la sandbox ne voit pas ce que Food ajoute après sa création", "Crème" not in names(visible(SAND)))
check("T8  Food ne voit pas ce qu'on essaie dans la sandbox", "Yaourt (essai)" not in names(visible(FOOD)))
check("T8  la sandbox voit POLARIIS tel que Food le voyait à sa création", visible(SAND)["Activities"][press]["equation"] == visible(FOOD)["Activities"][press]["equation"])
r_pol4_before = visible(SAND)["Activities"][press]["equation"]
save("Activities", lou, i=press, equation="jus = 0.66 * orange", level="patch"); r_pol4 = release(POL, lou)
check("T8  une nouvelle release de POLARIIS ne change pas la sandbox", visible(SAND)["Activities"][press]["equation"] == r_pol4_before)
check("T8  … mais change Food, qui suit les releases", visible(FOOD)["Activities"][press]["equation"] == "jus = 0.66 * orange")

# ------------------------------------------------------------------ T9 revenir en v1
v1 = visible(POL, row("ProjectReleases", r_pol1)["released_at"])
check("T9  POLARIIS relu en 1.0 : ni « Lait 2 % » ni la nouvelle équation", "Lait 2 %" not in names(v1) and v1["Activities"][press]["equation"] == "jus = 0.6 * orange")

# ------------------------------------------------------------------ T10 push « modifie l'original »
elec_food = save("Activities", ed, project=FOOD, label="Électricité QC (copie Food)", equation="e = 0.9", copied_from=elec, copied_at=now)
f_food = save("Flows", ed, project=FOOD, activity=press, name="électricité du pressage (Food)", provider=elec_food)
push2 = ins("PushRequests", from_project=FOOD, to_project=POL, status="open", created_by=ed, created_at=tick())
ins("PushItems", push=push2, content_type=CT["Activities"], object_pk=elec_food, proposal="modify_original", decision="modify_original")
save("Activities", lou, i=elec, equation=row("Activities", elec_food)["equation"], log_project=POL, push=push2, level="patch")
check("T10 l'original prend le contenu de la copie, visible dans POLARIIS", visible(POL)["Activities"][elec]["equation"] == "e = 0.9")
r_pol5 = release(POL, lou)
check("T10 à la release, le flux de Food pointe vers l'original", row("Flows", f_food)["provider"] == elec)
check("T10 la copie est archivée", row("Activities", elec_food)["status"] == "archived")

# ------------------------------------------------------------------ T11 suppression et rapport propre à Agropur
save("ProjectDependencies", michel, i=dep_agr, accepted_release=r_pol5, accepted_by=michel, accepted_at=now)
f_agr_lait = save("Flows", michel, project=AGR, activity=press, name="lait 2 % (Agropur)", modality=lait2)
save("Modalities", lou, i=lait2, status="deleted", change="delete", level="major")
r_pol6 = release(POL, lou)
changed = {(r["content_type"], r["object_pk"]) for r in db.execute("SELECT * FROM ChangeLog WHERE release=?", (r_pol6,))}
agr_rows = [r for r in live("Flows").values() if r["project"] == AGR]       # les lignes d'Agropur et leurs FK vers d'autres objets
agr_uses = {(CT["Modalities"], r["modality"]) for r in agr_rows if r["modality"]} | {(CT["Activities"], r[k]) for r in agr_rows for k in ("activity", "provider") if r[k]}
report = changed & agr_uses
check(f"T11 rapport pour Agropur avant d'accepter {vname(r_pol6)} : il touche un objet qu'Agropur utilise", report == {(CT["Modalities"], lait2)})
check("T11 tant qu'Agropur n'accepte pas, il garde la modalité", "Lait 2 %" in names(visible(AGR)))
check(f"T11 une suppression classée majeure fait passer à {vname(r_pol6)}", vname(r_pol6).startswith("2."))

# ------------------------------------------------------------------ T12 doublons entre sous-projets frères
a = save("Modalities", ed, project=FOOD, name="Lait d'avoine", parent=milk)
b = save("Modalities", lou, project=TRANS, name="Lait d'avoine", parent=milk)
for sp, obj in ((FOOD, a), (TRANS, b)):
    pr = ins("PushRequests", from_project=sp, to_project=POL, status="decided", created_by=lou, created_at=tick())
    ins("PushItems", push=pr, content_type=CT["Modalities"], object_pk=obj, proposal="add", decision="accept_alongside")
dups = [k for k in names(visible(POL)) if names(visible(POL)).count(k) > 1]
check("T12 deux sous-projets frères poussent la même modalité : le projet la voit deux fois (contrôle nécessaire à l'acceptation)", "Lait d'avoine" in dups)

# ------------------------------------------------------------------ T13 un run note ce qu'il a lu
run = ins("Runs", label="librairie Agropur v1")
for p in (AGR, POL, SUPER):
    dep = db.execute("SELECT accepted_release FROM ProjectDependencies WHERE project=? AND depends_on=?", (AGR, p)).fetchone()
    rel = dep[0] if dep else None
    ins("RunInputs", run=run, project=p, release=rel, read_at=row("ProjectReleases", rel)["released_at"] if rel else now)
check("T13 le run d'Agropur note POLARIIS lu en " + vname(r_pol5) + " : on peut le rejouer", db.execute("SELECT release FROM RunInputs WHERE run=? AND project=?", (run, POL)).fetchone()[0] == r_pol5)

print(f"\n{ok_count} vérifications passées.")

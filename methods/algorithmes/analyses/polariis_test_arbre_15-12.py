"""Peut-on retrouver la place d'une activité dans l'arbre de procédé à partir de son action, sans colonne ?
Règle testée : en partant de l'UF, la place d'une activité est l'occurrence de son action la plus proche de la place
de son consommateur (on remonte l'arbre depuis celle-ci jusqu'à trouver l'action dans le sous-arbre). Sinon, elle
prend la place de son consommateur."""
from collections import defaultdict
# Arbre : nœud -> (action, parent)
arbre = {"Production": ("Producing", None), "Transformation": ("Transforming", None),
         "Culture": ("Cultivating", "Production"), "Récolte": ("Harvesting", "Culture"), "Stockage@Récolte": ("Storing", "Récolte"),
         "Pressage": ("Pressing", "Transformation"), "Stockage@Transformation": ("Storing", "Transformation")}
enfants = defaultdict(list)
for n, (a, p) in arbre.items(): enfants[p].append(n)
def sous_arbre(n):
    out = [n]
    for e in enfants[n]: out += sous_arbre(e)
    return out
def place(action, place_conso):
    n = place_conso
    while True:
        cand = [m for m in (sous_arbre(n) if n else list(arbre)) if arbre[m][0] == action]
        if len(cand) == 1: return cand[0], ""
        if len(cand) > 1: return place_conso, f"ambigu ({', '.join(cand)})"
        if n is None: return place_conso, "action absente de l'arbre : place du consommateur"
        n = arbre[n][1]
# Système : activité -> (action, impact direct par unité, [(input, quantité)])
# « stockage d'oranges » est UNE seule activité, utilisée par le jus et par la récolte
sys_ = {"jus": ("Pressing", 0.010, [("stockage d'oranges", 2.0), ("culture d'orange", 2.0), ("électricité (BAFU)", 0.1)]),
        "culture d'orange": ("Cultivating", 0.030, [("récolte", 1.0)]),
        "récolte": ("Harvesting", 0.004, [("stockage d'oranges", 0.5)]),
        "stockage d'oranges": ("Storing", 0.002, []),
        "électricité (BAFU)": ("Electricity production", 0.002, [])}   # background : son action n'est pas dans l'arbre
contrib = defaultdict(float); notes = []
def parcours(act, qte, place_conso):
    action, r2, inputs = sys_[act]
    p, note = place(action, place_conso)
    if note: notes.append(f"{act} → {p} ({note})")
    contrib[p] += qte * r2
    for i, q in inputs: parcours(i, qte * q, p)
parcours("jus", 1.0, None)
for p in sorted(contrib): print(f"  {p:28s} {contrib[p]:.4f}")
print("  total", round(sum(contrib.values()), 4))
for n in notes: print("  note :", n)
tier0 = defaultdict(float)
for p, v in contrib.items():
    r = p
    while arbre[r][1]: r = arbre[r][1]
    tier0[r] += v
print("  tier 0 :", {k: round(v, 4) for k, v in tier0.items()})

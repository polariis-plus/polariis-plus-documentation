# -*- coding: utf-8 -*-
"""Modifications de l'UML POLARIIS pour les projets, le partage et les releases (17/12/2026).
Même format que polariis_uml_schema_spec_15_12.py : chaque table a un nom, un bloc, un statut, une couleur,
un rôle, des colonnes (nom, type, obligatoire, explication, provenance), des unicités et des règles.
Le script vérifie que chaque FK pointe vers une table existante ou ajoutée et que chaque unicité porte
sur des colonnes qui existent."""

EXISTING = {  # tables de l'UML du 20/11 (et du 15/12 pour Runs et Libraries) que les tables ci-dessous référencent
    "Users", "Activities", "Flows", "Libraries", "Runs", "ContentTypes",
}

T = []
def table(name, bloc, statut, couleur, role, cols, unique=None, regles=None, avant=None, prov=""):
    T.append(dict(name=name, bloc=bloc, statut=statut, couleur=couleur, role=role, cols=cols,
                  unique=unique or [], regles=regles or [], avant=avant, prov=prov))

def c(name, typ, req, expl, prov=""):
    return dict(name=name, typ=typ, req=req, expl=expl, prov=prov)

L27 = "🟢 réunion du 27/11"; L16 = "🟢 Lou, 16/12"; CL = "💡 Claude"; EF = "🟡 réunion EF"

BLOCS = {
    "P": "Projets et rôles",
    "R": "Releases et journal des changements",
    "S": "Partage : push",
    "V": "Hors MVP",
}

# ------------------------------------------------------------------ P. Projets et rôles
table("Projects", "P", "modified", "modeller",
  "Un projet, à n'importe lequel des niveaux : le super projet, un projet (POLARIIS, Agropur, EF 4.0), un sous-projet "
  "(Food, Acier), et aussi une sandbox ou une variante de projet, qui se comportent comme des sous-projets d'un genre particulier.",
  [c("name", "string", True, "Nom affiché : « POLARIIS », « Agropur », « Food ».", "🟢 UML du 20/11"),
   c("description", "string", False, "", "🟢 UML du 20/11"),
   c("kind", "choice [super | project | subproject | sandbox | variant]", True,
     "Le niveau. Un seul super projet. Une sandbox et une variante de projet ont toujours un parent sous-projet.", L16),
   c("parent", "FK Projects", False,
     "Le projet qui le contient : vide pour le super projet et pour un projet ; un projet pour un sous-projet ; un sous-projet pour une sandbox ou une variante. "
     "Une sandbox peut aussi avoir pour parent une variante (16/12).", L16),
   c("visibility", "choice [open | closed]", True,
     "Ouvert : tout utilisateur connecté le lit et peut le pointer (POLARIIS). Fermé : seuls ses membres le voient (Agropur). Remplace `is_common`.",
     "🟢 Lou, 17/11 (projet soit ouvert soit fermé en MVP)"),
   c("status", "choice [active | archived]", True, "Une sandbox abandonnée est archivée, pas supprimée : une librairie peut s'appuyer dessus."),
   c("created_by", "FK Users", True, ""),
   c("created_at", "datetime", True, "")],
  unique=[["parent", "name"]],
  avant="Projects : name*, description, is_common*",
  regles=["`is_common` disparaît : « commun » se dit `visibility = open` (POLARIIS est un projet ouvert comme un autre, 16/12).",
          "Un sous-projet, une sandbox et une variante héritent des membres de leur parent, sauf ligne contraire dans `ProjectMembers` (à confirmer).",
          "Le nom du niveau « projet parent » n'existe plus : on dit « projet » (Lou, 16/12)."],
  prov=L16)

table("ProjectMembers", "P", "modified", "admin",
  "Le rôle d'une personne dans un projet. Une ligne par personne et par projet.",
  [c("project", "FK Projects", True, ""),
   c("user", "FK Users", True, ""),
   c("role", "choice [owner | editor | contributor | reviewer | reader]", True,
     "Propriétaire : un éditeur qui choisit les autres éditeurs ; éditeur : modifie tout ; contributeur : modifie seulement les valeurs de paramètres ; "
     "reviewer : relit ; lecteur : lit.", L27),
   c("review_scope", "string", False,
     "Pour un reviewer, la typologie qu'il relit, s'il ne relit pas tout le projet. Relire un sous-projet entier, c'est être reviewer de ce sous-projet. "
     "La forme exacte d'une typologie n'est pas définie.", L27 + " (reviewer aussi par typologie) · forme : 💡 Claude")],
  unique=[["project", "user"]],
  avant="Projects_Members : project*, user*, role* [editor | reader | verifier | admin]",
  regles=["Les rôles `verifier` et `admin` disparaissent : `reviewer` remplace `verifier` ; « admin » n'est plus un rôle de projet.",
          "Qui accepte un push et sort une release ? Lou parle de « l'admin du projet ». Proposition : le propriétaire (💡 Claude, à trancher).",
          "Les règles d'accès par caractéristiques sont en V2 (27/11) : pas de colonne pour elles."],
  prov=L27)

table("ProjectDependencies", "P", "new", "auto",
  "Ce qu'un projet voit d'un autre projet, et dans quel état. C'est la table qui dit « Agropur lit POLARIIS 2.4 », "
  "« Food lit la dernière release de POLARIIS », « la sandbox lit Food tel qu'il était le 3 mars ».",
  [c("project", "FK Projects", True, "Le projet qui lit."),
   c("depends_on", "FK Projects", True, "Le projet lu."),
   c("mode", "choice [release | live | pinned]", True,
     "release : on lit une release du projet lu (un sous-projet lit la dernière release de son projet ; Agropur lit la release de POLARIIS qu'il a acceptée). "
     "live : on lit son état courant (une variante de projet suit sa ligne principale). pinned : on lit son état à une date (une sandbox).",
     L16 + " (releases, sandbox figée) · live pour la variante : " + CL),
   c("accepted_release", "FK ProjectReleases", False,
     "La release lue (* si mode = release). Accepter une nouvelle release, c'est changer cette valeur : tout ou rien (MVP). "
     "Pour un sous-projet, elle suit automatiquement la dernière release de son projet.", L16),
   c("pinned_at", "datetime", False, "L'instant lu (* si mode = pinned) : la création de la sandbox.", L16 + " (sandbox = copie figée ; épinglage, Lou penche pour)"),
   c("accepted_by", "FK Users", False, "Qui a accepté la release, pour un projet qui dépend d'un autre projet."),
   c("accepted_at", "datetime", False, "")],
  unique=[["project", "depends_on"]],
  regles=["Créée automatiquement : un sous-projet dépend de son projet (release) ; une sandbox de son sous-projet (pinned) ; une variante de son sous-projet (live) ; tout projet dépend du super projet (release).",
          "Créée à la main : un projet qui pioche dans un autre (Agropur → POLARIIS).",
          "Un projet ne lit pas un sous-projet d'un autre projet (proposition de Claude, à trancher : piste contraire de Lou, 16/12)."],
  prov=L16)

# ------------------------------------------------------------------ R. Releases et journal
table("ProjectReleases", "R", "new", "auto",
  "Une release d'un projet : le moment où l'admin rend visibles d'un coup les changements en attente. "
  "Une release ne copie rien : elle note un instant, et l'historique des tables permet de relire le projet tel qu'il était à cet instant.",
  [c("project", "FK Projects", True, ""),
   c("major", "int", True, "2 dans 2.4.1."),
   c("minor", "int", True, "4 dans 2.4.1."),
   c("patch", "int", True, "1 dans 2.4.1."),
   c("label", "string", False, "Un nom d'édition, s'il y en a un : « 2027.1 », « 2027.1.test ».", L27 + " (édition de test)"),
   c("kind", "choice [release | test]", True, "Une édition de test ne se propage pas aux sous-projets ni aux projets dépendants.", L27),
   c("released_at", "datetime", True, "L'instant de la release. Lire le projet « en 2.4 », c'est lire ses tables à cet instant."),
   c("released_by", "FK Users", True, "L'admin qui a décidé la release.", L16),
   c("level", "choice [patch | minor | major]", True,
     "Le niveau de la release : celui du plus gros changement qu'elle contient. Le barème qui classe chaque changement reste à définir.",
     CL + " (plus gros changement) · le numéro dit la structure : " + L16),
   c("notes", "string", False, "Les notes de version, en clair.")],
  unique=[["project", "major", "minor", "patch", "label"]],
  regles=["Une release publiée ne se modifie jamais.", "On garde l'historique au minimum pour revenir en v1 (27/11) : c'est l'historique des tables qui le permet, pas une copie."],
  prov=L16)

table("ChangeLog", "R", "new", "auto",
  "Le journal des changements d'un projet : une ligne par objet ajouté, modifié, supprimé, déplacé ou renommé. "
  "L'état avant et après est dans l'historique de la table de l'objet ; le journal dit de quel genre de changement il s'agit, "
  "à quel niveau il compte, par quel push il est arrivé, et dans quelle release il est sorti.",
  [c("project", "FK Projects", True, "Le projet où le changement a été fait (ou accepté)."),
   c("content_type", "FK ContentTypes", True, "La table de l'objet (mécanisme `ContentType` de Django)."),
   c("object_pk", "int", True, "L'identifiant de l'objet dans sa table."),
   c("change_type", "choice [add | modify | delete | move | rename]", True,
     "Ajout ; modification ; suppression ; déplacement (parent changé dans une taxonomie) ; renommage (seul un libellé change).", CL + " (condition de la piste du barème)"),
   c("level_suggested", "choice [patch | minor | major]", False, "Le niveau proposé automatiquement d'après le type de changement et la table, quand le barème existera."),
   c("level", "choice [patch | minor | major]", False, "Le niveau retenu par l'admin. Vide tant qu'il n'a pas relevé la proposition."),
   c("changed_by", "FK Users", True, ""),
   c("changed_at", "datetime", True, ""),
   c("push", "FK PushRequests", False, "Le push par lequel le changement est arrivé, s'il vient d'un sous-projet."),
   c("release", "FK ProjectReleases", False, "La release qui l'a rendu visible. Vide = en attente.", L16)],
  regles=["Le rapport propre à chaque projet dépendant se calcule : les changements de la release qui touchent un objet qu'il utilise (pointé, ou sous une couche d'ajouts).",
          "Le refus à la carte (V2) se posera sur ces lignes : voir `RefusedChanges`."],
  prov=L16 + " (piste du barème) · " + CL)

table("RunInputs", "R", "new", "auto",
  "Ce qu'un run de librairie a lu : pour chaque projet lu, la release ou l'instant. Rejouer un calcul, c'est relire ces états.",
  [c("run", "FK Runs", True, "Le run (table proposée le 15/12)."),
   c("project", "FK Projects", True, "Un projet lu par le run : celui de la librairie, ceux dont il dépend, le super projet."),
   c("release", "FK ProjectReleases", False, "La release lue, pour un projet lu en release."),
   c("read_at", "datetime", True, "L'instant lu : celui de la release, ou celui du run pour un projet lu en direct (une sandbox, une variante).")],
  unique=[["run", "project"]],
  regles=["Répond à la question ouverte du 30/11 « la librairie gèle-t-elle aussi la version des éléments qu'elle a lus ? » : oui, par cette table.",
          "L'algorithme de librairie d'un projet lit la dernière release de ce projet (27/11 : une activité ajoutée reste invisible à l'algorithme jusqu'à la release)."],
  prov=L27 + " · " + CL)

# ------------------------------------------------------------------ S. Partage : push
table("PushRequests", "S", "new", "modeller",
  "Un push : un sous-projet propose ses ajouts ou ses modifications à son projet, comme une pull request.",
  [c("from_project", "FK Projects", True, "Le sous-projet qui pousse (ou le projet, pour un push vers un projet dont il dépend)."),
   c("to_project", "FK Projects", True, "Le projet qui reçoit."),
   c("message", "string", False, "Ce que le push apporte, en clair."),
   c("status", "choice [open | decided | withdrawn]", True, "Ouvert tant que l'admin n'a pas tranché chaque élément."),
   c("created_by", "FK Users", True, ""),
   c("created_at", "datetime", True, ""),
   c("decided_by", "FK Users", False, "L'admin qui a tranché."),
   c("decided_at", "datetime", False, "")],
  regles=["Le push est dans le MVP (Lou, 16/12).", "Un push d'un projet vers un projet dont il dépend (Agropur → POLARIIS) suit la même table ; Lou ne l'a pas encore dit explicitement pour le MVP."],
  prov=L16)

table("PushItems", "S", "new", "modeller",
  "Un élément d'un push : un objet ajouté en couche d'ajouts, ou une copie liée dont on propose les modifications. Chaque élément est tranché à part.",
  [c("push", "FK PushRequests", True, ""),
   c("content_type", "FK ContentTypes", True, "La table de l'objet poussé."),
   c("object_pk", "int", True, "L'objet poussé (la modalité ajoutée, la copie liée de l'activity model)."),
   c("proposal", "choice [add | modify_original]", True, "add : un objet nouveau à intégrer ; modify_original : une copie liée dont les modifications portent sur l'original."),
   c("decision", "choice [pending | modify_original | accept_alongside | refuse]", True,
     "L'admin modifie l'original ; accepte à côté, comme une autre activité générique ou gen+ ; ou refuse.", L16),
   c("origin_changed", "boolean", False,
     "Calculé à l'ouverture du push : l'original a changé depuis la copie. L'admin doit alors comparer trois états, pas deux.", CL + " (condition du push en MVP)"),
   c("release", "FK ProjectReleases", False, "La release qui a publié l'élément. Vide = accepté et en attente, ou refusé.", L16),
   c("note", "string", False, "")],
  unique=[["push", "content_type", "object_pk"]],
  regles=["Accepté (ajout ou « à côté ») : l'objet reste dans le sous-projet jusqu'à la release, et le projet le voit déjà ; à la release, son `project` devient celui du projet. Même identifiant (Lou, 16/12).",
          "« Modifie l'original » : l'original prend le contenu de la copie ; à la release, les références du sous-projet vers la copie sont reportées sur l'original et la copie est archivée (proposition de Claude).",
          "Refusé : l'objet reste dans le sous-projet, rien ne change."],
  prov=L16)

# ------------------------------------------------------------------ V. Hors MVP
table("RefusedChanges", "V", "new", "modeller",
  "V2 : un changement d'une release qu'un projet dépendant refuse en l'acceptant pour le reste. Pas dans le MVP (tout ou rien).",
  [c("project", "FK Projects", True, "Le projet qui refuse."),
   c("change", "FK ChangeLog", True, "Le changement refusé."),
   c("how", "choice [keep_old_copy | mask_addition]", True,
     "Garder une copie liée de l'ancien état (Lou) ; ou masquer un ajout (Claude : refuser un ajout n'a pas d'ancien état à garder).", L16 + " · " + CL),
   c("kept_copy_pk", "int", False, "La copie liée gardée, si how = keep_old_copy."),
   c("refused_by", "FK Users", True, ""),
   c("refused_at", "datetime", True, "")],
  unique=[["project", "change"]],
  regles=["Imposés, donc jamais ici : une modalité feuille ajoutée sans valeurs, une dimension ajoutée (Lou, 16/12).",
          "Refusables : les valeurs arrivées avec une feuille, une modification de l'équation ou des profils d'une gen pointée (Lou, 16/12)."],
  prov="V2 · " + L16)

# ------------------------------------------------------------------ Colonnes ajoutées à des tables existantes
CONTENT_TABLES = [  # tables de contenu : chaque ligne appartient à un projet
    "Dimensions", "Modalities", "Taxonomies", "TaxonomyLevels", "TaxonomyModality", "DimensionLinks", "Synonyms",
    "Profils", "Clauses", "ClauseProfils", "ClauseModalities",
    "Activities", "Flows", "ActivityContextes", "ClauseConstraints", "ClauseConstraintMembers", "UpstreamConstraints", "RulesImplications",
    "ProcessTrees", "ElementProcessTrees",
    "Parameter", "ScopeSet", "Scope", "ParameterMeasure", "ParameterValues", "Equation",
    "data_sources", "Authors", "ModelReferences", "Libraries",
]
ADDED_COLS = [
  ("toutes les tables de contenu", c("project", "FK Projects", True,
     "Le projet propriétaire de la ligne — sur chaque table, pas seulement sur les racines. Une couche d'ajouts, c'est justement une ligne d'un projet "
     "accrochée à un objet d'un autre projet : un flux d'Agropur sur un activity model de POLARIIS, une modalité de Food sous `Milk`.",
     L16 + " (couche d'ajouts) · conséquence : " + CL)),
  ("toutes les tables de contenu", c("created_by", "FK Users", True, "Déjà prévu dans ta note.")),
  ("toutes les tables de contenu", c("created_at", "datetime", True, "Déjà prévu.")),
  ("toutes les tables de contenu", c("updated_at", "datetime", False, "Déjà prévu.")),
  ("Activities, Flows, Equation, Taxonomies, TaxonomyModality", c("copied_from", "FK (même table)", False,
     "L'original, pour une copie liée. Remplace le `duplicated_from ???` de ta note : on ne duplique plus pour ajouter, on copie pour modifier.", L16)),
  ("Activities, Flows, Equation, Taxonomies, TaxonomyModality", c("copied_at", "datetime", False,
     "L'instant de l'original qui a été copié (sa release, en général). Sert à dire « l'original a changé depuis ».", CL)),
]
HISTORY = ("Chaque table de contenu a sa table d'historique, générée par django-simple-history : une ligne par création, modification ou "
           "suppression, avec l'auteur et la date. Ces tables ne se dessinent pas dans l'UML. Elles permettent de lire n'importe quel projet "
           "à n'importe quel instant (`as_of`), relations comprises si les clés étrangères sont des `HistoricForeignKey`.")
REMOVED_NOTES = [
  ("Note « Les tables filles héritent du projet de leur parent »", "Une ligne fille peut appartenir à un autre projet que son parent : c'est la couche d'ajouts."),
  ("Note « ajouter duplicated_from sur Modalities, Taxonomies et TaxonomyModality ??? »", "Remplacée par `copied_from` + `copied_at`, sur les tables où l'on peut modifier l'objet d'un autre projet."),
  ("Projects.is_common", "Remplacée par `visibility`."),
  ("Projects_Members.role = verifier | admin", "Remplacés par les cinq rôles du 27/11."),
]

# ------------------------------------------------------------------ Vérifications automatiques
import re
names = {t["name"] for t in T}
errors = []
for t in T:
    colnames = [x["name"] for x in t["cols"]]
    if len(colnames) != len(set(colnames)): errors.append(f"{t['name']} : colonne en double")
    for x in t["cols"]:
        m = re.match(r"FK (\w+)", x["typ"])
        if m and m.group(1) not in names | EXISTING: errors.append(f"{t['name']}.{x['name']} : FK vers une table inconnue {m.group(1)}")
    for u in t["unique"]:
        for k in u:
            if k not in colnames: errors.append(f"{t['name']} : unicité sur une colonne absente ({k})")
GENERIC = {"notes": "Remarque libre.", "note": "Remarque libre.", "description": "Description libre.",
           "created_by": "Qui a créé la ligne.", "created_at": "Date de création.", "project": "Le projet concerné.",
           "user": "La personne.", "refused_by": "Qui a refusé.", "refused_at": "Date du refus.",
           "decided_at": "Date de la décision.", "accepted_at": "Date de l'acceptation.", "changed_by": "Qui a fait le changement.",
           "changed_at": "Date du changement.", "push": "Le push concerné."}
for t in T:
    for x in t["cols"]:
        if not x["expl"]: x["expl"] = GENERIC.get(x["name"], "")
_empty = [(t["name"], x["name"]) for t in T for x in t["cols"] if not x["expl"]]
assert not _empty, _empty
if __name__ == "__main__":
    print("tables :", len(T), "| colonnes :", sum(len(t["cols"]) for t in T), "| erreurs :", errors or "aucune")

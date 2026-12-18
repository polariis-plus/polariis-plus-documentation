# -*- coding: utf-8 -*-
"""Spécification des modifications de l'UML POLARIIS (15/12/2026).
Chaque table : nom, bloc, statut, couleur, rôle, colonnes (nom, type, obligatoire, explication, provenance),
unicité, règles. Le script vérifie que chaque FK pointe vers une table existante ou ajoutée,
qu'aucune table ne porte son propre identifiant, et que chaque colonne d'unicité existe."""

EXISTING = {  # tables de l'UML du 14/12 que les nouvelles tables référencent
    "Activities", "Flows", "Profils", "Users", "Projects", "data_sources", "AllocationMethods", "Unities",
    "Taxonomies", "ElementProcessTrees", "ProcessTrees", "Dimensions", "Modalities", "Parameter", "Measures",
}

# statut : new | modified | replaces | removed ; couleur : admin (#dae8fc) | auto (#d5e8d4) | modeller (blanc)
T = []
def table(name, bloc, statut, couleur, role, cols, unique=None, regles=None, avant=None, prov=""):
    T.append(dict(name=name, bloc=bloc, statut=statut, couleur=couleur, role=role, cols=cols,
                  unique=unique or [], regles=regles or [], avant=avant, prov=prov))

def c(name, typ, req, expl, prov=""):
    return dict(name=name, typ=typ, req=req, expl=expl, prov=prov)

L14 = "🟢 Lou, 14/12"; L02 = "🟢 Lou, 02/12"; L15 = "🟢 Lou, 15/12"; CL = "💡 Claude"; DOC = "🟢 doc"

# ------------------------------------------------------------------ A. Licences et bases externes
table("Licences", "A", "new", "admin",
  "Chaque licence ou contrat sous lequel une donnée est diffusée. Remplie et datée par un admin qui a lu le texte. "
  "C'est elle que l'algorithme d'instanciation consulte pour savoir quels jeux de données il peut prendre.",
  [c("name", "string", True, "Nom de la licence ou du contrat : « Licence Ouverte Etalab 2.0 », « EULA ecoinvent 3.10 », « Conditions BAFU:2026 »."),
   c("licence_kind", "choice [open | open_with_conditions | proprietary | contract]", True, "Grande famille, pour filtrer vite. Le détail est dans LicenceRights."),
   c("url", "string", False, "Lien vers le texte officiel."),
   c("summary", "string", False, "Résumé en clair de ce que dit le texte, pour un lecteur qui ne lira pas le contrat."),
   c("requires_attribution", "boolean", True, "La licence oblige à citer la source (BAFU, Etalab)."),
   c("attribution_text", "string", False, "La mention à reproduire telle quelle (* si requires_attribution = VRAI)."),
   c("share_alike", "boolean", True, "La licence impose la même licence aux données dérivées (CC BY-SA, ODbL) : une librairie qui s'appuie dessus en hérite."),
   c("read_by", "FK Users", True, "L'admin qui a lu le contrat."),
   c("read_at", "date", True, "La date de lecture : ce qui est noté vaut à cette date, un contrat peut changer."),
   c("valid_until", "date", False, "Fin du contrat, s'il en a une (une licence ecoinvent achetée pour la durée d'un projet). Après cette date, un calcul n'est plus refaisable."),
   c("notes", "string", False, "")],
  unique=[["name"]], prov=L14 + " (table des licences et contrats, à créer par des admins)")

table("LicenceRights", "A", "new", "admin",
  "Ce qu'une licence permet, canal par canal. Une ligne par licence et par canal.",
  [c("licence", "FK Licences", True, "La licence concernée."),
   c("channel", "choice [unit_processes | aggregated_inventory | impact_results | platform_display | file_export | commercial_use]", True,
     "Le canal : détenir et diffuser les processus unitaires, diffuser un inventaire agrégé, diffuser des scores d'impact, les afficher sur la plateforme, les exporter en fichier, en faire un usage commercial."),
   c("permission", "choice [allowed | forbidden | conditional]", True, "Permis, interdit, ou permis sous condition."),
   c("condition", "string", False, "La condition, écrite en clair (* si conditional). Elle peut porter sur ce qu'on fait (« sous forme statique, dans un rapport ») ou sur qui le fait (« usages académiques en France, PME et ONG françaises de l'agroalimentaire »)."),
   c("notes", "string", False, "")],
  unique=[["licence", "channel"]], prov=L14)

table("BackgroundDatabases", "A", "replaces", "admin",
  "Une base externe dans une version donnée (BAFU 2026, ecoinvent 3.10 cut-off, Agribalyse 3.1.1). Remplace `BackgroundDatabase` (« à revoir »).",
  [c("data_source", "FK data_sources", True, "La base et sa version, telles que `data_sources` les décrit déjà (`database_name`, `database_version`) : on ne les recopie pas ici. Sert aussi à citer la base."),
   c("system_model", "choice [cutoff | apos | consequential | unknown]", True, "Modèle système. Un mélange de modèles dans un système de produit est accepté mais signalé au reviewer.", L02),
   c("licence", "FK Licences", True, "La licence de la base. Un jeu de données repris d'une autre base peut avoir la sienne (BackgroundDatasets.embedded_from)."),
   c("biosphere", "FK ExternalNomenclatures", True, "La liste de flux élémentaires de la base, telle qu'elle est diffusée."),
   c("rules_disclosure", "string", False, "Ce qu'on sait de ses règles (méthode d'allocation, coupures), divulgué au reviewer quand la librairie l'utilise.", L02),
   c("notes", "string", False, "")],
  unique=[["data_source", "system_model"]],
  avant="BackgroundDatabase : name*, Version, Metadata [ ] — note « ajouter équivalent de table Activities »",
  regles=["`Metadata [ ]` disparaît : chaque information a sa colonne.", "L'équivalent d'`Activities` demandé dans ta note est la table `BackgroundDatasets`."])

table("BackgroundImports", "A", "new", "auto",
  "Un import d'une base dans le projet Brightway partagé. Une base peut être importée plusieurs fois (un mapping corrigé, un autre importeur) : chaque import est figé, et les calculs pointent vers l'import qu'ils ont utilisé.",
  [c("background_database", "FK BackgroundDatabases", True, "La base importée."),
   c("importer", "string", True, "L'outil et sa version : « importeur BAFU::2026 de Maxime, v… », « bw2io 0.9.17 »."),
   c("brightway_database_name", "string", True, "Le nom de la base dans le projet Brightway partagé."),
   c("calc_biosphere", "FK ExternalNomenclatures", True, "La biosphère de calcul sur laquelle ses flux élémentaires ont été reliés (biosphère ecoinvent 3.9 de bw2io, par exemple)."),
   c("biosphere_mapping", "FK MappingSets", False, "La correspondance utilisée pour relier ses flux à la biosphère de calcul (vide si la base est déjà écrite sur cette biosphère)."),
   c("content_hash", "string", True, "Hachage du contenu importé. Deux imports de même version mais reliés autrement ont deux hachages : c'est le cas 7 de la clé."),
   c("unlinked_flow_count", "int", False, "Nombre de flux élémentaires restés non reliés à l'import."),
   c("imported_by", "FK Users", True, ""),
   c("imported_at", "date", True, ""),
   c("status", "choice [active | superseded]", True, "« superseded » quand un import plus récent le remplace ; il reste pour les calculs qui l'ont utilisé.")],
  unique=[["content_hash"]], prov=L14 + " (O1 : bases entières, importées une fois par version)")

table("BackgroundDatasets", "A", "new", "auto",
  "Les jeux de données d'une base externe : l'équivalent d'`Activities` pour le background. Un lien de la librairie vers un provider externe pointe ici. "
  "Les profils POLARIIS viennent de l'extraction d'ontologie (celle de BAFU du 11/11 en a déjà lu 10 658).",
  [c("background_database", "FK BackgroundDatabases", True, "La base dont il fait partie."),
   c("external_id", "string", True, "Son identifiant dans la base d'origine. Le type exact (UUID openLCA, code Brightway) se choisira après le premier import de BAFU par Noël : il doit rester stable d'un import à l'autre."),
   c("name", "string", True, "Son nom dans la base d'origine."),
   c("reference_product", "string", True, "Le nom de son produit de référence."),
   c("unit", "FK Unities", True, "L'unité de son output, ramenée à une unité POLARIIS à l'import : l'export vérifie que l'unité d'un input égale celle de son provider (Brightway ne convertit rien)."),
   c("location", "FK Profils", True, "Son lieu, dans la taxonomie de Location."),
   c("action_profil", "FK Profils", False, "Son profil d'action POLARIIS, pour que le choix du provider puisse le trouver."),
   c("output_profil", "FK Profils", False, "Le profil de son output de référence."),
   c("mapping_confidence", "choice [exact | close | approximate | uncertain]", False, "La qualité de la correspondance entre ce jeu de données et ses profils POLARIIS. Reprend la colonne de la feuille `external_datasets` du template : le choix du provider peut s'en servir pour pénaliser un provider externe mal mappé.", "🟢 template"),
   c("mapping_notes", "string", False, "Pourquoi ce mapping, et ses réserves (colonne de la feuille `external_datasets`).", "🟢 template"),
   c("embedded_from", "FK BackgroundDatabases", False, "Si c'est un jeu de données repris d'une autre base (un processus ecoinvent fourni dans Agribalyse) : sa licence est celle de cette base-là."),
   c("notes", "string", False, "")],
  unique=[["background_database", "external_id"]], prov="🟢 note de Lou dans l'UML (« ajouter équivalent de table Activities »)")

# ------------------------------------------------------------------ B. Flux élémentaires et méthodes
table("ExternalNomenclatures", "B", "new", "admin",
  "Une liste de flux élémentaires externe, dans une version : biosphère ecoinvent 3.9 ou 3.10, flux EF 3.1, flux de BAFU, liste d'IW+. "
  "Une biosphère de calcul en est une.",
  [c("name", "string", True, "Nom de la liste."),
   c("version", "string", True, ""),
   c("brightway_database_name", "string", False, "Le nom de la base biosphère correspondante dans Brightway (biosphere3, ecoinvent-3.10-biosphere)."),
   c("licence", "FK Licences", False, ""),
   c("data_source", "FK data_sources", False, ""),
   c("notes", "string", False, "")],
  unique=[["name", "version"]], prov=L14)

table("ExternalElementaryFlows", "B", "new", "admin",
  "Les flux élémentaires d'une liste externe, importés tels quels. Les flux de POLARIIS, eux, restent des profils de l'ontologie E (Substance × Compartiment…) : ils se relient à ceux-ci par ElementaryFlowMappings.",
  [c("nomenclature", "FK ExternalNomenclatures", True, "La liste dont il fait partie."),
   c("external_id", "string", True, "Son identifiant dans la liste (UUID ou code)."),
   c("name", "string", True, ""),
   c("compartment", "string", True, ""),
   c("subcompartment", "string", False, ""),
   c("unit", "string", True, "Son unité, telle que la liste la donne."),
   c("cas_number", "string", False, ""),
   c("location", "string", False, "Certaines listes ont des flux localisés."),
   c("notes", "string", False, "")],
  unique=[["nomenclature", "external_id"]], prov=L14)

table("MappingSets", "B", "new", "admin",
  "Une table de correspondance versionnée entre deux listes de flux élémentaires, ou entre les flux de POLARIIS et une liste. Sa version entre dans l'empreinte des calculs.",
  [c("name", "string", True, ""),
   c("version", "string", True, ""),
   c("source_nomenclature", "FK ExternalNomenclatures", False, "La liste de départ. Vide = les flux élémentaires de POLARIIS (profils de l'ontologie E)."),
   c("target_nomenclature", "FK ExternalNomenclatures", True, "La liste d'arrivée, en général une biosphère de calcul."),
   c("author", "string", True, "Qui l'a produite : Départ de Sentier, Maxime, randonneur_data, GLAD."),
   c("data_source", "FK data_sources", False, ""),
   c("status", "choice [draft | for_review | published | archived]", True, "Seule une correspondance publiée peut servir à un calcul publié."),
   c("created_at", "date", True, "")],
  unique=[["name", "version"]], prov=L14)

table("ElementaryFlowMappings", "B", "new", "modeller",
  "Une ligne de correspondance : tel flux (de POLARIIS ou d'une liste externe) correspond à tel flux d'une autre liste.",
  [c("mapping_set", "FK MappingSets", True, "La table de correspondance dont la ligne fait partie."),
   c("source_profil", "FK Profils", False, "Le flux élémentaire POLARIIS, écrit comme un profil (* si la correspondance part des flux de POLARIIS)."),
   c("source_flow", "FK ExternalElementaryFlows", False, "Le flux de départ dans une liste externe (* sinon)."),
   c("target_flow", "FK ExternalElementaryFlows", True, "Le flux d'arrivée."),
   c("conversion_factor", "number", True, "1 en général. Autre chose si les unités diffèrent, ou si un flux se partage entre plusieurs (sols : « transformation de… vers… » d'un côté, deux flux de l'autre)."),
   c("match_type", "choice [exact | close | broader | narrower | one_to_many]", True, "La qualité de la correspondance, comme dans les correspondances de GLAD."),
   c("notes", "string", False, "")],
  unique=[["mapping_set", "source_profil", "source_flow", "target_flow"]], prov=L14,
  regles=["Exactement une des deux colonnes `source_profil` et `source_flow` est remplie."])

table("ImpactMethods", "B", "modified", "admin",
  "Une méthode d'impact dans une version et une variante : IMPACT World+ 2.2.1 footprint, EF 3.1, IPCC 2021.",
  [c("name", "string", True, "IMPACT World+, EF, IPCC."),
   c("version", "string", True, "2.2.1, 3.1, 2021."),
   c("variant", "string", False, "footprint, expert, avec ou sans absorption du CO₂ biogénique. Pour une base grand public, Maxime recommande la version footprint, donc un carbone biogénique neutre."),
   c("source", "FK data_sources", True, "Ta colonne `source`, précisée."),
   c("calc_biosphere", "FK ExternalNomenclatures", True, "La biosphère sur laquelle ses facteurs sont écrits. Un flux qui n'arrive pas sur elle n'a pas de facteur."),
   c("biogenic_carbon_convention", "choice [neutral | uptake_and_release | not_applicable]", True, "Sa convention pour le carbone biogénique, à comparer avec celle de l'inventaire (cadrage)."),
   c("has_regionalized_cfs", "boolean", True, "Le fichier contient des facteurs par pays ou région (cas d'IW+)."),
   c("licence", "FK Licences", False, ""),
   c("method_file_hash", "string", True, "Hachage du fichier de méthode importé : il entre dans l'empreinte du calcul d'impact."),
   c("notes", "string", False, "")],
  unique=[["name", "version", "variant"]], avant="ImpactMethods : name, version, variant, source : FK")

table("ImpactIndicators", "B", "modified", "admin",
  "Un indicateur d'une méthode : changement climatique, épuisement de l'eau, santé humaine… Renomme `ImpactIndicator` au pluriel, comme les autres tables.",
  [c("impact_method", "FK ImpactMethods", True, "Ta colonne `Method`, renommée selon la convention (minuscules, nom de la table visée)."),
   c("name", "string", True, ""),
   c("unit", "string", True, "kg CO₂-eq, m³ monde-eq, DALY… Pas une FK `Unities` : ces unités n'entrent pas dans les familles d'unités."),
   c("level", "choice [midpoint | endpoint | area_of_protection | single_score]", True, "Ton choix [midpoint | endpoint | AoP], avec deux précisions : « AoP » devient un niveau d'agrégation (la somme d'une aire de protection) et un score unique s'ajoute."),
   c("area_of_protection", "choice [human_health | ecosystem_quality | resources | none]", False, "Ta colonne `AoP`, en liste fermée plutôt qu'en texte libre, pour regrouper sans fautes de frappe."),
   c("brightway_key", "string", True, "Le nom de l'indicateur dans Brightway (un tuple). Sans lui, on ne sait pas relier un score calculé à sa ligne."),
   c("display_order", "int", False, "Ordre d'affichage."),
   c("notes", "string", False, "")],
  unique=[["impact_method", "name"]], avant="ImpactIndicator : Method : FK ImpactMethod, name, unit, level [midpoint|endpoint|AoP], AoP : string")

table("CharacterizationFactors", "B", "new", "admin",
  "Les facteurs de caractérisation importés depuis le fichier de chaque méthode, en lecture seule. Ils servent à l'avertissement « ce flux n'est caractérisé par aucune méthode » quand on crée un flux, au rapport des flux non caractérisés, et à recalculer R4.",
  [c("indicator", "FK ImpactIndicators", True, ""),
   c("flow", "FK ExternalElementaryFlows", True, "Le flux de la biosphère de calcul de la méthode."),
   c("value", "number", True, ""),
   c("location", "FK Profils", False, "La région du facteur, dans la taxonomie de Location, s'il est régionalisé. Vide = facteur par défaut."),
   c("notes", "string", False, "")],
  unique=[["indicator", "flow", "location"]], prov=L14 + " (avertissement à la création d'un flux) ; table 💡 Claude",
  regles=["Solution d'attente : l'hypothèse du 16/09 (un facteur écrit comme une valeur de paramètre) reste ouverte. Si elle est retenue, cette table devient une vue."])

# ------------------------------------------------------------------ C. Cadrage de la librairie
table("Libraries", "C", "modified", "modeller",
  "Une version d'une librairie : son cadrage et son statut. Une ligne par version ; une version publiée est figée.",
  [c("name", "string", True, ""),
   c("version_label", "string", True, "v1, v2…"),
   c("previous_version", "FK Libraries", False, "La version dont celle-ci est la suite. Vide pour la première."),
   c("description", "string", False, ""),
   c("status", "choice [draft | for_review | published | archived]", True, "Inchangé. Publiée = figée : plus aucun run, plus aucune modification ; une correction fait une nouvelle version."),
   c("uf_measure", "FK Measures", True, "La grandeur dans laquelle les UF sont exprimées (masse, volume) : c'est elle qui fait qu'un même flux a une unité différente dans deux librairies (LIB-A en kg, LIB-B en L dans la doc). Reprise de l'UML du 14/09.", DOC),
   c("instantiation_mode", "choice [automatic | semi_automatic]", True, "Le mode de l'algorithme. Le « mode EF 4.0 », où le contributeur choisit ou guide providers et valeurs, est le mode semi-automatique, à concevoir.", L14),
   c("biogenic_carbon_modelling", "choice [neutral | uptake_and_release]", True, "Comment l'inventaire modélise le carbone biogénique. Il doit être compatible avec la convention des méthodes autorisées.", L14 + " (Q2)"),
   c("distribution_licence", "FK Licences", False, "La licence sous laquelle la librairie est publiée. Elle doit respecter celles de ses sources (partage à l'identique, pas de revente…)."),
   c("reviewed_by", "FK Users", False, "Le reviewer : la publication se fait après revue.", DOC),
   c("published_at", "date", False, ""),
   c("notes", "string", False, "")],
  unique=[["name", "version_label"]],
  avant="Libraries : name*, description, status*, polariis_version* : FK, background_version* : FK, notes",
  regles=["Ajouter `Libraries` à ta note « À RAJOUTER SUR LES TABLES SUIVANTES » (project, created_by, created_at, updated_at) ; ses tables filles héritent du projet. L'unicité (name, version_label) vaut dans un projet.",
          "`background_version` disparaît : une librairie peut puiser dans BAFU et dans plusieurs librairies publiées. Remplacée par `LibraryBackgrounds`.",
          "`polariis_version` désignait la version de la librairie publiée (Lou, 15/12) : c'est `version_label`, avec `previous_version` pour la chaîne des versions.",
          "Une autre chose, à ne pas confondre : la version du socle sur laquelle la librairie est calculée (l'Édition, ou les versions de sections type × secteur dont tu parles). Elle se reliera quand la conversation sur les projets aura tranché. D'ici là, l'empreinte des calculs reste juste : elle hache le contenu exporté, donc tout changement du socle qui touche la librairie la change."])

table("LibraryBackgrounds", "C", "new", "modeller",
  "Les bases externes et les librairies POLARIIS publiées que la librairie a le droit d'utiliser comme background, dans l'ordre de recherche.",
  [c("library", "FK Libraries", True, ""),
   c("background_database", "FK BackgroundDatabases", False, "Une base externe."),
   c("source_library", "FK Libraries", False, "Une librairie POLARIIS publiée, utilisée comme base externe. Elle doit être publiée.", L02),
   c("priority", "int", True, "L'ordre de recherche entre les bases."),
   c("scope_expr", "FK Profils", False, "Pour imposer une base sur une partie seulement (ecoinvent pour [EnergyType]). Vide = pour tout."),
   c("notes", "string", False, "")],
  unique=[["library", "background_database", "source_library", "scope_expr"]],
  regles=["Exactement une des deux colonnes `background_database` et `source_library` est remplie.",
          "Remplace les règles DEF-020 (`database_order`) et DEF-021 (`imposed_databases`) de `DefaultRules` : une même information ne doit vivre qu'à un endroit."])

table("LibraryAcceptedLicences", "C", "new", "modeller",
  "Les licences que la librairie accepte pour ses sources. Le choix du provider ne retient que les jeux de données dont toutes les licences sont dans cette liste.",
  [c("library", "FK Libraries", True, ""),
   c("licence", "FK Licences", True, ""),
   c("notes", "string", False, "")],
  unique=[["library", "licence"]], prov=L14)

table("LibraryImpactMethods", "C", "new", "modeller",
  "Les méthodes que la librairie autorise ou impose. Le cadrage fixe la méthode et sa variante ; la version exacte se choisit au calcul (ImpactCalculations).",
  [c("library", "FK Libraries", True, ""),
   c("method_name", "string", True, "IMPACT World+, EF…"),
   c("variant", "string", False, "footprint, expert…"),
   c("is_required", "boolean", True, "VRAI si la méthode est obligatoire (EF 3.1 pour une librairie EF)."),
   c("notes", "string", False, "")],
  unique=[["library", "method_name", "variant"]], prov=L14 + " (Q2)",
  regles=["Pas de FK vers une ligne d'`ImpactMethods` : elle figerait la version, ce que Q2 réserve au calcul."])

table("DefaultRules", "C", "modified", "admin",
  "Le catalogue immuable des règles ⚙ du cadrage. Inchangé sur le fond ; trois corrections.",
  [c("domain", "choice [provider_choice | value_choice | allocation | unit | dqr]", True, "La liste de la doc (28/09). « provider|choice » était une coquille ; `value_choice` manquait ; `data_gap` est absorbé par `value_choice` — à confirmer."),
   c("rule_key", "string", True, ""),
   c("rule_value", "string", True, ""),
   c("scope_expr", "FK Profils", False, "Était `FK Space`, relevé comme erreur le 14/09 : la portée d'une règle est un profil ([EnergyType], [Sector = Food])."),
   c("status", "choice [active | deprecated]", True, "Immuable : on désactive, on ne modifie pas."),
   c("notes", "string", False, "")],
  avant="DefaultRules : domain* [allocation | data_gap | provider|choice | unit | dqr], rule_key*, rule_value*, scope_expr : FK Space, status*, notes",
  regles=["Les règles qui choisissent des bases (DEF-020, DEF-021) passent dans `LibraryBackgrounds`."])

table("LibraryRuleSet", "C", "new", "modeller",
  "Les règles que la librairie choisit, et leur priorité. C'est le gel des règles de la doc : il entre dans l'empreinte des calculs.",
  [c("library", "FK Libraries", True, ""),
   c("rule", "FK DefaultRules", True, ""),
   c("priority", "int", True, "La plus haute gagne ; une égalité est une erreur de configuration."),
   c("frozen_at", "date", True, "Date du gel des règles, à la création de la librairie (reprise de l'UML du 14/09).")],
  unique=[["library", "rule"]], prov=DOC + " (le gel des règles)")

table("LibrarySystems", "C", "new", "modeller",
  "Le réseau canonique et les variantes d'une librairie. Une variante ne stocke que les liens qu'elle remplace (dans LibraryLinks).",
  [c("library", "FK Libraries", True, ""),
   c("system_kind", "choice [canonical | variant]", True, "Un seul « canonical » par librairie."),
   c("base_system", "FK LibrarySystems", False, "Pour une variante : le réseau canonique dont elle remplace des liens (* si variant)."),
   c("label", "string", True, "« canonique », « jus pressé à l'électricité hydro »."),
   c("description", "string", False, "")],
  prov=L14 + " (D1, D2)")

table("LibraryDemands", "C", "new", "modeller",
  "Les UF demandées au cadrage, et le système qui répond à chacune.",
  [c("library", "FK Libraries", True, ""),
   c("requested_profil", "FK Profils", True, "Le profil d'UF demandé."),
   c("system", "FK LibrarySystems", True, "Le réseau canonique, ou la variante créée pour cette demande. Les variantes demandées font partie de la librairie publiée.", L14 + " (D2)"),
   c("resolved_node", "FK LibraryNodes", False, "Le nœud qui répond, rempli par l'algorithme."),
   c("demanded_quantity", "number", False, "La quantité demandée (1 L). Les résultats restent stockés par unité ; on la garde pour retrouver la demande telle qu'elle a été faite (reprise de l'UML du 14/09)."),
   c("added_by_run", "FK Runs", True, "Le run qui a traité la demande (reprise de l'UML du 14/09)."),
   c("is_published_fu", "boolean", True, "UF publiée : on garde son inventaire et ses contributions au moment du calcul (S3). La définition reste à préciser."),
   c("constraints_note", "string", False, "Les contraintes ciblées de la demande (électricité hydro pour le pressage). Elles n'ont pas encore de structure : elles dépendent du panier de la demande, côté algorithme d'instanciation."),
   c("notes", "string", False, "")],
  unique=[["library", "requested_profil", "system"]])

# ------------------------------------------------------------------ D. Résolution (générée par l'algorithme)
table("Runs", "D", "new", "auto",
  "Les passes successives de l'algorithme sur une librairie (table de la doc, absente de l'UML). Un calcul dit jusqu'à quel run il porte.",
  [c("library", "FK Libraries", True, ""),
   c("trigger", "choice [initial | add_uf | rerun_after_answers | rerun_pass2]", True, "Ce qui a déclenché le run. `add_uf` (reprise de l'UML du 14/09) : une UF ajoutée après coup, puisqu'une librairie se remplit en plusieurs runs."),
   c("requested_by", "FK Users", True, ""),
   c("status", "choice [running | finished | failed]", True, ""),
   c("started_at", "date", True, ""),
   c("finished_at", "date", False, "")],
  prov=DOC, regles=["Aucun run sur une librairie publiée."])

table("LibraryActivities", "D", "new", "auto",
  "Les instances : chaque activité spécifiée telle qu'elle est instanciée dans la librairie, et son avancement (table `library_activities` de la doc). Une même spécifiée peut y avoir plusieurs instances, qui diffèrent par les dimensions héritées ayant servi à choisir une valeur (🟢 Lou, 29/11).",
  [c("library", "FK Libraries", True, ""),
   c("activity", "FK Activities", True, "L'activité spécifiée. Elle est partagée entre librairies ; ce qui dépend du cadrage vit ici et dans les tables suivantes."),
   c("inherited_profile", "FK Profils", False, "Les dimensions héritées de l'amont qui ont servi à choisir une valeur, marquées « hérité » (🟢 Lou, 29/11 : deux pressages de rendements différents sont deux instances ; le transport de pommes bio et celui de pommes conventionnelles restent une seule instance). Vide si aucune. Elles se connaissent après la connexion, au moment de quantifier.", "🟢 Lou, 29/11 (la règle) et 18/12 (la correction)"),
   c("state", "choice [specified | connected | quantified | allocated | verified]", True, "La liste fusionnée de la doc (28/09)."),
   c("depth_from_fu", "int", False, ""),
   c("verified_by", "FK Users", False, ""),
   c("verified_at", "date", False, ""),
   c("last_run", "FK Runs", True, "Le dernier run qui l'a traitée.")],
  unique=[["library", "activity", "inherited_profile"]], prov=DOC,
  regles=["Dans l'unicité, un `inherited_profile` vide compte comme une valeur (sinon deux instances sans dimension héritée passeraient).",
          "Seule une activité spécifiée y entre. Les états connectée, quantifiée, allouée et vérifiée sont des états de l'activité DANS cette librairie : ils ne s'écrivent jamais dans `Activities`."])

table("LibraryFlowResolutions", "D", "new", "auto",
  "L'unité et la quantité résolues de chaque flux dans la librairie : la moitié « quantité » de `library_flows` de la doc. Le provider part dans LibraryLinks.",
  [c("library_activity", "FK LibraryActivities", True, "L'instance dont ce flux est résolu : deux instances d'une même activité n'ont pas les mêmes quantités."),
   c("flow", "FK Flows", True, ""),
   c("unit", "FK Unities", True, "L'unité résolue, calculée : la même activité peut avoir une unité différente dans deux librairies."),
   c("quantity", "number", True, "La quantité pour une unité de l'output de référence de l'activité, avant allocation. Négative pour un flux substitué."),
   c("last_run", "FK Runs", True, ""),
   c("notes", "string", False, "")],
  unique=[["library_activity", "flow"]], prov=DOC + " ; découpage 💡 Claude",
  regles=["La quantité dépend de l'instance, jamais directement du système. Une valeur peut dépendre de l'amont (ancrage amont, cas 1 à 3 en MVP, 🟢 Lou 29/11) : quand une variante change une dimension héritée qui sert à une valeur, l'activité concernée a une autre instance dans cette variante (c'est la « copie » que la doc annonçait le 14/10)."])

table("LibraryNodes", "D", "new", "auto",
  "Les processus que Brightway calcule : une activité de la librairie avec un seul output de référence, après allocation. C'est l'objet auquel se rattachent les résultats.",
  [c("library_activity", "FK LibraryActivities", True, "L'instance dont le nœud est un output : la librairie et l'activité spécifiée se lisent sur elle."),
   c("reference_flow", "FK Flows", True, "Son output de référence. Une activité à deux coproduits donne deux nœuds."),
   c("is_allocated", "boolean", True, "VRAI si le nœud vient d'une allocation."),
   c("brightway_code", "string", True, "Son code dans la base Brightway de la librairie : l'identifiant POLARIIS, pour réattacher le résultat.", L02),
   c("notes", "string", False, "")],
  unique=[["library_activity", "reference_flow"], ["brightway_code"]],
  regles=["L'activité de l'instance est une activité spécifiée (toutes ses clauses fermées, ce que l'algorithme vérifie) ; `reference_flow` est un flux fonctionnel de cette activité : un output avec `flow_type` = reference product ou co-product, ou, pour une activité de traitement, l'input de déchet qu'elle traite (une fois `flow_type` corrigé). Un déchet produit n'a pas de nœud (la peau du pressage) : il est connecté à son traitement par un lien.",
          "Le nœud ne copie rien de l'activité : son profil, ses flux et leurs équations restent dans `Activities` et `Flows`. Ce qui dépend du cadrage (quantités, liens, parts allouées, résultats) vit dans les tables de librairie."],
  prov=L02 + " (résultat rattaché à l'activité instanciée et allouée) ; " + L15 + " (la librairie arrive allouée)")

table("LibraryAllocationShares", "D", "new", "auto",
  "Ce que l'allocation a fait : la part de chaque flux d'une activité multifonctionnelle attribuée à chacun de ses nœuds.",
  [c("node", "FK LibraryNodes", True, ""),
   c("flow", "FK Flows", True, "Un input ou un flux élémentaire de l'activité multifonctionnelle."),
   c("allocation_method", "FK AllocationMethods", True, "La méthode appliquée à ce flux. Règle de Lou du 15/12 : la `preferred_allocation_method` de l'input prime, sauf si une règle de la librairie impose sa méthode à toute la librairie ; un input sans préférence prend la méthode de la librairie. Le choix se relit après coup, puisque les règles sont figées (`LibraryRuleSet.frozen_at`) : pas besoin d'une colonne de plus."),
   c("share", "number", True, "La part attribuée au nœud. Sur les nœuds d'une même activité, les parts d'un flux font 1.")],
  unique=[["node", "flow"]], prov=L15)

table("LibraryLinks", "D", "new", "auto",
  "Les liens : le provider de chaque input, système par système. Le réseau canonique a tous ses liens ; une variante n'a que ceux qu'elle remplace (D1).",
  [c("library_activity", "FK LibraryActivities", True, "L'instance dont le flux est connecté : deux instances d'une même activité peuvent avoir des providers différents (c'est même ce qui les sépare)."),
   c("system", "FK LibrarySystems", True, ""),
   c("flow", "FK Flows", True, "Le flux à connecter : un input technosphère qui n'est pas un flux d'ombre (`flow_shadow = neither`), ou un output de déchet (`flow_nature = waste`), connecté à son traitement (Lou, 15/12) ; l'export Brightway prévoit déjà le signe négatif de ce cas."),
   c("provider_node", "FK LibraryNodes", False, "Un provider POLARIIS, de cette librairie ou d'une librairie publiée."),
   c("provider_system", "FK LibrarySystems", False, "Si le provider est dans une librairie publiée : lequel de ses systèmes (* dans ce cas). Un même nœud n'a ni le même amont ni les mêmes licences selon le système.", CL + " (13.5)"),
   c("provider_dataset", "FK BackgroundDatasets", False, "Un provider externe."),
   c("provider_step", "choice [0 | 1 | 2 | 3a | 3b | none]", True, "L'étape du run qui a trouvé le provider (doc, 28/09). `provider_is_proxy` s'en déduit : 3a ou 3b."),
   c("q_repr", "number", False, "La ressemblance du provider retenu (1 aux étapes 0, 1 et 2)."),
   c("link_origin", "choice [algorithm | guided | manual]", True, "Qui a choisi : l'algorithme, l'algorithme guidé par le contributeur, ou le contributeur (mode EF 4.0).", L14),
   c("last_run", "FK Runs", True, "")],
  unique=[["system", "library_activity", "flow"]], prov=L14 + " (D1)",
  regles=["Au plus une des colonnes `provider_node` et `provider_dataset` est remplie ; aucune seulement si `provider_step = none` (flag).",
          "Les shadow flows n'ont jamais de lien : ils ne sont pas exportés comme échanges."])

table("NodeLicences", "D", "new", "auto",
  "Les licences qu'atteint chaque nœud dans chaque système, calculées à l'export en suivant les liens (test B). C'est ce que lit le choix du provider dans une librairie publiée.",
  [c("system", "FK LibrarySystems", True, ""),
   c("node", "FK LibraryNodes", True, ""),
   c("licence", "FK Licences", True, ""),
   c("via_database", "FK BackgroundDatabases", False, "La base atteinte qui porte cette licence."),
   c("via_library", "FK Libraries", False, "Ou la librairie publiée par laquelle elle arrive.")],
  unique=[["system", "node", "licence", "via_database", "via_library"]], prov=L14,
  regles=["Même règle que pour les résultats : une variante n'a de lignes que pour les nœuds dont l'amont change ; sinon on lit celles du canonique."])

# ------------------------------------------------------------------ E. Calculs et résultats
table("InventoryCalculations", "E", "replaces", "auto",
  "Un calcul d'inventaire figé : tout ce qui peut changer un inventaire (R6), sauf la méthode. Remplace la moitié de `Calculations`.",
  [c("library", "FK Libraries", True, "Ta colonne `library`."),
   c("library_state_run", "FK Runs", True, "Ta colonne `run_id` : le dernier run inclus. Une librairie en brouillon peut être calculée pour vérifier ; un résultat publié ne porte que sur une librairie publiée."),
   c("calc_biosphere", "FK ExternalNomenclatures", True, "La biosphère de calcul."),
   c("biosphere_mapping", "FK MappingSets", True, "La correspondance des flux élémentaires de POLARIIS vers la biosphère de calcul (celles des backgrounds sont sur BackgroundImports)."),
   c("export_checksum", "string", True, "Ta colonne `contract_checksum` : le hachage de ce que l'export écrit dans Brightway (proposition : la liste des processus et de leurs échanges, triée, sérialisée en JSON à clés triées, UTF-8)."),
   c("engine_versions", "string", True, "Ta colonne : bw2data, bw2calc, bw_processing, matrix_utils, solveur."),
   c("monte_carlo_iterations", "int", False, "Vide pour un calcul déterministe."),
   c("random_seed", "int", False, ""),
   c("fingerprint", "string", True, "Hachage SHA-256 de tout ce qui peut changer un nombre : les colonnes ci-dessus, les règles gelées, les imports de background, le mapping. Jamais l'auteur ni la date."),
   c("is_recomputable", "boolean", True, "On peut encore refaire exactement ce calcul (S3)."),
   c("recomputable_until", "date", False, "Par exemple la fin d'une licence."),
   c("status", "choice [running | done | failed | superseded]", True, "Ta colonne `status`, en liste."),
   c("created_by", "FK Users", True, ""),
   c("created_at", "date", True, "")],
  unique=[["fingerprint"]], prov=L14 + " (clé et deux fiches de calcul)",
  regles=["Tous les imports de background utilisés (CalculationBackgrounds) doivent être reliés à la même biosphère de calcul que lui.",
          "Le hachage du fichier exporté couvre les nœuds, quantités et liens : si une règle a changé puis qu'un run a été relancé, l'empreinte change aussi (cas 9 de la clé)."],
  avant="Calculations : library : FK, run_id : FK, background : FK ?, impactMethods : FK, engine_versions, contract_checksum, created_at : date, status :")

table("CalculationBackgrounds", "E", "new", "auto",
  "Les backgrounds qu'un calcul d'inventaire a utilisés : ta colonne `background : FK ?`, qui devient une table parce qu'il y en a plusieurs.",
  [c("inventory_calculation", "FK InventoryCalculations", True, ""),
   c("background_import", "FK BackgroundImports", False, "Un import d'une base externe."),
   c("source_calculation", "FK InventoryCalculations", False, "Pour une librairie publiée utilisée comme background : le calcul de cette librairie sur lequel on se branche.")],
  regles=["Exactement une des deux colonnes `background_import` et `source_calculation` est remplie."])

table("ImpactCalculations", "E", "new", "auto",
  "Un calcul d'impact figé : un calcul d'inventaire + une méthode exacte. Remplace l'autre moitié de `Calculations` (ta colonne `impactMethods`).",
  [c("inventory_calculation", "FK InventoryCalculations", True, ""),
   c("impact_method", "FK ImpactMethods", True, "La méthode exacte : nom, version, variante. Elle doit respecter les contraintes du cadrage (LibraryImpactMethods) et avoir la même biosphère de calcul que le calcul d'inventaire."),
   c("regionalization", "choice [none | edges | spatialized_biosphere]", True, "Pas de régionalisation, edges (facteurs posés sur les échanges), ou biosphère spatialisée (flux localisés dans une nouvelle base biosphère, comme regioinvent)."),
   c("regionalization_tool_version", "string", False, ""),
   c("location_proxy_taxonomy", "FK Taxonomies", False, "La taxonomie de Location qui sert à remonter au parent quand un lieu manque (CA-QC → CA).", L14),
   c("contribution_coverage", "number", True, "Règle de stockage des contributions : la part de l'impact à couvrir (0,95).", L14 + " (13.3)"),
   c("contribution_min", "int", True, "Au moins tant de contributions (20)."),
   c("contribution_max", "int", True, "Au plus tant (500)."),
   c("fingerprint", "string", True, "Hachage : empreinte du calcul d'inventaire + méthode (clé complète, version, empreinte du fichier de facteurs) + régionalisation + règle de couverture des contributions (ce qu'on stocke en dépend)."),
   c("status", "choice [running | done | failed | superseded]", True, ""),
   c("created_by", "FK Users", True, ""),
   c("created_at", "date", True, "")],
  unique=[["fingerprint"]], prov=L14)

table("CalculationArchives", "E", "new", "auto",
  "Les fichiers archivés de chaque calcul : matrices et table d'index, pour refaire toute analyse en Python sans recréer le projet Brightway (13.2). Chaque fichier dit ce qu'il est.",
  [c("inventory_calculation", "FK InventoryCalculations", True, ""),
   c("impact_calculation", "FK ImpactCalculations", False, "* si le fichier est celui d'une méthode."),
   c("file_role", "choice [library_datapackage | background_datapackage | method_datapackage | matrix_index]", True, "Le test G3 a montré le piège : deux méthodes chargées ensemble s'additionnent sans message."),
   c("background_import", "FK BackgroundImports", False, "* si background_datapackage. Ces fichiers sont partagés entre calculs."),
   c("path", "string", True, ""),
   c("file_hash", "string", True, "")],
  unique=[["inventory_calculation", "file_role", "impact_calculation", "background_import"]], prov=L14 + " (13.2)")

table("NodeImpactResults", "E", "replaces", "auto",
  "R1 et R2 de chaque nœud, pour chaque indicateur. Remplace `OutputResults`.",
  [c("impact_calculation", "FK ImpactCalculations", True, "Ta colonne `Calculation`."),
   c("system", "FK LibrarySystems", True, "Le même nœud n'a pas le même R1 dans le réseau canonique et dans une variante."),
   c("node", "FK LibraryNodes", True, "Remplace tes deux colonnes `Activity_id` et `output_reference_flow_id` : le nœud est l'activité allouée, qui désigne déjà son output."),
   c("indicator", "FK ImpactIndicators", True, ""),
   c("statistic", "choice [deterministic | mean | median | sd | p2_5 | p97_5]", True, "« deterministic » sans Monte Carlo."),
   c("cumulated", "number", True, "R1 : impact cumulé par unité de l'output de référence du nœud."),
   c("direct", "number", True, "R2 : impact direct par unité.")],
  unique=[["impact_calculation", "system", "node", "indicator", "statistic"]], prov=L14 + " (clé)",
  avant="OutputResults : Calculation : FK, Activity_id : FK, output_reference_flow_id : FK LibraryFlow, ImpactIndicator : FK, cumulated (R1) : nb, direct (R2) : nb",
  regles=["Pour une variante, on stocke les nœuds des instances propres à la variante et ceux en aval d'un lien remplacé (critère structurel : on suit les liens, on ne compare pas des valeurs) ; une ligne absente vaut celle du canonique. Lou, 15/12."])

table("ProviderImpactResults", "E", "new", "auto",
  "R1 des jeux de données externes branchés directement comme providers. Avec les liens, ils donnent R3 (la part de chaque input) sans nouveau calcul.",
  [c("impact_calculation", "FK ImpactCalculations", True, ""),
   c("dataset", "FK BackgroundDatasets", True, ""),
   c("indicator", "FK ImpactIndicators", True, ""),
   c("statistic", "choice [deterministic | mean | median | sd | p2_5 | p97_5]", True, ""),
   c("cumulated", "number", True, "R1 du jeu de données.")],
  unique=[["impact_calculation", "dataset", "indicator", "statistic"]])

table("NodeInventoryResults", "E", "new", "auto",
  "R6 : l'inventaire cumulé des UF publiées, stocké au moment du calcul (S3). Il ne dépend pas de la méthode.",
  [c("inventory_calculation", "FK InventoryCalculations", True, ""),
   c("system", "FK LibrarySystems", True, ""),
   c("node", "FK LibraryNodes", True, ""),
   c("flow", "FK ExternalElementaryFlows", True, "Le flux élémentaire, dans la biosphère de calcul."),
   c("statistic", "choice [deterministic | mean | median | sd | p2_5 | p97_5]", True, ""),
   c("amount", "number", True, "Quantité par unité de l'output de référence du nœud.")],
  unique=[["inventory_calculation", "system", "node", "flow", "statistic"]], prov=L14 + " (S3)")

table("NodeContributions", "E", "new", "auto",
  "R5 : les contributions des processus à une UF publiée, gardées selon la règle de couverture, plus une ligne « reste » (13.3).",
  [c("impact_calculation", "FK ImpactCalculations", True, ""),
   c("system", "FK LibrarySystems", True, ""),
   c("node", "FK LibraryNodes", True, "L'UF."),
   c("indicator", "FK ImpactIndicators", True, ""),
   c("rank", "int", True, "1 pour la plus grande contribution en valeur absolue ; 0 pour le reste."),
   c("contributor_node", "FK LibraryNodes", False, "Le processus contributeur, s'il est dans POLARIIS."),
   c("contributor_dataset", "FK BackgroundDatasets", False, "Ou s'il est dans un background."),
   c("value", "number", True, ""),
   c("rest_count", "int", False, "Ligne « reste » seulement : combien de processus il regroupe."),
   c("rest_max", "number", False, "Ligne « reste » seulement : la plus grande contribution qu'il contient.")],
  unique=[["impact_calculation", "system", "node", "indicator", "rank"]], prov=L14 + " (S3, 13.3)",
  regles=["Les contributions par étape du cycle de vie ou par nœud de l'arbre de procédé ne se stockent pas : elles se recalculent depuis l'archive (13.2)."])

table("CalculationDiagnostics", "E", "new", "auto",
  "Les avertissements produits à la création de la librairie et à chaque calcul : flux non caractérisés, proxys de lieu, mélanges de versions, conflits de licence.",
  [c("library", "FK Libraries", True, ""),
   c("inventory_calculation", "FK InventoryCalculations", False, "Vide pour un avertissement émis à la création de la librairie."),
   c("impact_calculation", "FK ImpactCalculations", False, ""),
   c("kind", "choice [unmapped_flow | flow_without_cf | unlinked_background_exchange | location_proxy | version_mix | system_model_mix | licence_conflict]", True,
     "« unmapped_flow » : flux non relié à la biosphère de calcul, notre erreur. « flow_without_cf » : flux relié mais hors du périmètre de la méthode. Les deux causes ne se règlent pas pareil.", L14 + " (13.4)"),
   c("severity", "choice [blocking | warning]", True, "« flow_without_cf » avertit. « unmapped_flow » doit bloquer au-delà d'un seuil, qui n'est pas encore fixé (ni sa mesure) ; en attendant, pour la PoC, il avertit et la liste est complète."),
   c("flow_profil", "FK Profils", False, "Le flux élémentaire POLARIIS concerné."),
   c("external_flow", "FK ExternalElementaryFlows", False, "Ou le flux externe concerné."),
   c("node", "FK LibraryNodes", False, ""),
   c("background_import", "FK BackgroundImports", False, ""),
   c("amount", "number", False, "Sa quantité dans l'inventaire, pour classer les avertissements."),
   c("message", "string", True, "")],
  prov=L14 + " (avertissement à la création de la librairie, garde-fous)")

# ------------------------------------------------------------------ Colonnes ajoutées à des tables existantes
ADDED_COLS = [   # content_fingerprint repoussée en V2 le 18/12 ; Activities.process_tree_node retirée le 15/12 ; activity_level retirée le 15/12 (Lou : l'algorithme déduit le cran des clauses)
  ("Activities", c("created_by_run", "FK Runs", False,
     "Le run qui a créé l'activité, quand c'est l'algorithme (activité spécifiée à l'étape 1 ou 3b, market généré). Vide = écrite par une personne. Ce n'est pas un propriétaire : une autre librairie peut réutiliser l'activité. Sert à la revue humaine des activités créées par l'algorithme.", "💡 Claude")),
  ("Activities", c("previous_version", "FK Activities", False,
     "La version que cette activité remplace. Règle actée par Lou le 18/12 : le contenu d'une activité (gen, gen+ ou spécifiée) se fige dès qu'une autre activité en descend ou qu'une librairie l'utilise ; une activité créée par un run naît figée. Changer ce contenu, c'est créer une nouvelle activité qui pointe vers l'ancienne ; l'ancienne passe au statut `obsolete`, que les nouveaux runs ignorent, et les librairies qui l'utilisent la gardent. Sans cette colonne, après quelques corrections, on ne sait plus quelle version obsolète correspond à quelle version courante.", "🟢 Lou, 18/12")),
]
ADDED_UNIQUE = {}   # content_fingerprint repoussée en V2 le 18/12 (V2-072, comme la signature des profils V2-042)
FIXES = [   # corrections de cohérence sur des colonnes existantes
  ("Flows.flow_type", "« forcément Other si input » empêche une activité de traitement (station d'épuration, compostage) de marquer comme flux de référence l'input de déchet qu'elle traite. Les déchets seront connectés à leur traitement (Lou, 15/12) : autoriser `reference product` sur un input de déchet (`flow_nature = waste`)."),
  ("Flows.parent_flow*", "Obligatoire pour tous les flux, alors qu'un flux d'une activité générique (gen) n'a pas de parent. À écrire « * si l'activité a un parent » : c'est par lui qu'un flux spécifié remonte au flux de sa gen."),
]

# ------------------------------------------------------------------ Tables retirées
REMOVED = [
  ("BackgroundDatabase", "Remplacée par `BackgroundDatabases` (identité de la base), `BackgroundImports` (ses imports) et `BackgroundDatasets` (ses jeux de données)."),
  ("Calculations", "Coupée en `InventoryCalculations` et `ImpactCalculations`, plus `CalculationBackgrounds` pour les backgrounds."),
  ("OutputResults", "Remplacée par `NodeImpactResults`."),
  ("ImpactIndicator", "Renommée `ImpactIndicators`."),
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
        if x["name"] in ("id", t["name"].lower() + "_id") : errors.append(f"{t['name']} porte son propre identifiant")
        if not m and x["name"].endswith("_id") and x["name"] != "external_id": errors.append(f"{t['name']}.{x['name']} : suffixe _id hors convention")
    for u in t["unique"]:
        for k in u:
            if k not in colnames: errors.append(f"{t['name']} : unicité sur une colonne absente ({k})")
# chaque table nouvelle est référencée ou référence quelque chose
refs = {}
for t in T:
    for x in t["cols"]:
        m = re.match(r"FK (\w+)", x["typ"])
        if m: refs.setdefault(m.group(1), set()).add(t["name"])
orphans = [t["name"] for t in T if t["name"] not in refs and not any(re.match(r"FK", x["typ"]) for x in t["cols"])]
if __name__ == "__main__":
    print("tables :", len(T), "| colonnes :", sum(len(t["cols"]) for t in T))
    print("par statut :", {s: sum(1 for t in T if t["statut"] == s) for s in ("new", "modified", "replaces")})
    print("erreurs :", errors or "aucune"); print("tables isolées :", orphans or "aucune")
    print("tables référencées par personne :", sorted(n for n in names if n not in refs))

# ------------------------------------------------------------------ Explications des colonnes laissées vides
GENERIC = {
  "notes": "Remarque libre.",
  "library": "La version de librairie concernée.",
  "system": "Le système : le réseau canonique ou une variante.",
  "node": "Le nœud concerné.",
  "licence": "La licence concernée.",
  "inventory_calculation": "Le calcul d'inventaire auquel la ligne appartient.",
  "impact_calculation": "Le calcul d'impact auquel la ligne appartient.",
  "indicator": "L'indicateur d'impact.",
  "statistic": "« deterministic » sans Monte Carlo ; sinon la statistique résumée.",
  "created_at": "Date de création.", "created_by": "Qui a lancé ou créé la ligne.",
  "last_run": "Le dernier run qui a écrit la ligne.",
  "description": "Description libre.",
  "data_source": "La source à citer (FK vers `data_sources`).",
  "version": "La version, telle que la source la nomme.",
  "name": "Le nom, tel que la source le donne.",
  "status": "L'état du calcul.",
  "value": "La valeur.",
}
SPECIFIC = {
  ("BackgroundImports", "imported_by"): "Qui a fait l'import (Noël pour la PoC).",
  ("BackgroundImports", "imported_at"): "Date de l'import.",
  ("ExternalElementaryFlows", "compartment"): "Le compartiment (air, eau, sol, ressource naturelle).",
  ("ExternalElementaryFlows", "subcompartment"): "Le sous-compartiment, si la liste en a un.",
  ("ExternalElementaryFlows", "cas_number"): "Le numéro CAS de la substance, utile pour relier deux listes.",
  ("MappingSets", "created_at"): "Date de la version.",
  ("CharacterizationFactors", "value"): "La valeur du facteur, dans l'unité de l'indicateur par unité du flux.",
  ("Libraries", "published_at"): "Date de publication, après revue.",
  ("DefaultRules", "rule_key"): "Ce que la règle décide (`database_order`, `method`, `value_proxy_allowed`…).",
  ("DefaultRules", "rule_value"): "La valeur de la règle (`mass`, `true`, `50`…).",
  ("LibraryRuleSet", "rule"): "La règle choisie dans le catalogue.",
  ("Runs", "requested_by"): "Qui a lancé le run.", ("Runs", "status"): "L'état du run.",
  ("Runs", "started_at"): "Début du run.", ("Runs", "finished_at"): "Fin du run.",
  ("LibraryActivities", "depth_from_fu"): "Sa distance à l'UF la plus proche, en nombre de liens.",
  ("LibraryActivities", "verified_by"): "Le reviewer qui l'a vérifiée.", ("LibraryActivities", "verified_at"): "Date de la vérification.",
  ("LibraryFlowResolutions", "flow"): "Le flux de l'activité (input, output ou flux élémentaire).",
  ("LibraryAllocationShares", "node"): "Le nœud qui reçoit la part.",
  ("NodeLicences", "node"): "Le nœud dont on suit l'amont.", ("NodeLicences", "licence"): "Une licence atteinte dans son amont.",
  ("InventoryCalculations", "random_seed"): "La graine du tirage aléatoire, pour refaire le même Monte Carlo.",
  ("ImpactCalculations", "regionalization_tool_version"): "La version d'edges ou de l'outil de spatialisation.",
  ("CalculationArchives", "path"): "Où le fichier est rangé.",
  ("CalculationArchives", "file_hash"): "Le hachage du fichier, pour vérifier qu'il n'a pas changé.",
  ("ProviderImpactResults", "dataset"): "Le jeu de données externe branché directement.",
  ("NodeInventoryResults", "node"): "L'UF publiée.",
  ("NodeContributions", "value"): "La contribution, dans l'unité de l'indicateur, par unité de l'UF.",
  ("CalculationDiagnostics", "node"): "Le nœud où le problème apparaît.",
  ("CalculationDiagnostics", "background_import"): "L'import en cause, si le problème vient d'un background.",
  ("CalculationDiagnostics", "message"): "Le message lisible pour le reviewer.",
  ("LibrarySystems", "description"): "Ce que la variante change, en clair.",
}
for t in T:
    for x in t["cols"]:
        if not x["expl"]:
            x["expl"] = SPECIFIC.get((t["name"], x["name"])) or GENERIC.get(x["name"], "")
_empty = [(t["name"], x["name"]) for t in T for x in t["cols"] if not x["expl"]]
assert not _empty, _empty

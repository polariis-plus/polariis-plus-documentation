# -*- coding: utf-8 -*-
"""Construit le schéma proposé dans SQLite (clés étrangères et unicités actives), y charge l'exemple du jus d'orange
et vérifie que les requêtes dont la PoC a besoin fonctionnent."""
import re, sqlite3
from polariis_uml_schema_spec_15_12 import T, EXISTING

db = sqlite3.connect(":memory:"); db.execute("PRAGMA foreign_keys = ON")
for name in sorted(EXISTING):
    db.execute(f'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY, label TEXT)')

def sqltype(t):
    m = re.match(r"FK (\w+)", t)
    if m: return f'INTEGER REFERENCES "{m.group(1)}"(id)'
    m = re.match(r"choice \[(.*)\]", t)
    if m:
        opts = ", ".join("'" + o.strip() + "'" for o in m.group(1).split("|"))
        return f"TEXT CHECK (val IN ({opts}))"
    return {"string": "TEXT", "number": "REAL", "int": "INTEGER", "boolean": "INTEGER", "date": "TEXT"}[t]

# ordre de création : une table après celles qu'elle référence (les auto-références sont permises)
pending = list(T); created = set(EXISTING); order = []
while pending:
    for t in pending:
        deps = {re.match(r"FK (\w+)", x["typ"]).group(1) for x in t["cols"] if x["typ"].startswith("FK")} - {t["name"]}
        if deps <= created:
            order.append(t); created.add(t["name"]); pending.remove(t); break
    else:
        # cycle (LibraryDemands -> LibraryNodes) : on crée quand même, SQLite accepte les FK vers des tables futures
        t = pending.pop(0); order.append(t); created.add(t["name"])
for t in order:
    cols = ["id INTEGER PRIMARY KEY"]
    for x in t["cols"]:
        ty = sqltype(x["typ"]).replace("val IN", f'"{x["name"]}" IN')
        cols.append(f'"{x["name"]}" {ty}' + (" NOT NULL" if x["req"] else ""))
    for u in t["unique"]:
        cols.append("UNIQUE (" + ", ".join(f'"{k}"' for k in u) + ")")
    db.execute(f'CREATE TABLE "{t["name"]}" (' + ", ".join(cols) + ")")
print("schéma créé :", len(order), "tables proposées +", len(EXISTING), "tables existantes simulées")

def ins(table, **kw):
    cur = db.execute(f'INSERT INTO "{table}" (' + ", ".join(f'"{k}"' for k in kw) + ") VALUES (" + ",".join("?" * len(kw)) + ")", list(kw.values()))
    return cur.lastrowid

# --- tables existantes simulées
u = ins("Users", label="lou"); noel = ins("Users", label="noel")
ds_bafu = ins("data_sources", label="BAFU:2026"); ds_ipcc = ins("data_sources", label="IPCC AR6")
p = {k: ins("Profils", label=k) for k in ["[FoodProduct = Orange juice]", "[Location = CA-QC]", "[Location = CA]", "elec QC", "elec hydro", "transport", "CO2 fossile air", "eau rivière"]}
act = {k: ins("Activities", label=k) for k in ["culture d'orange", "service de pressage – orange", "production de jus"]}
fl = {k: ins("Flows", label=k) for k in ["orange (output culture)", "service (output)", "jus (output)", "jus.orange (input)", "jus.service (input)",
                                          "service.électricité (input)", "culture.transport (input)", "culture.CO2 (émission)", "culture.eau (ressource)"]}
kg = ins("Unities", label="kg"); kwh = ins("Unities", label="kWh"); tkm = ins("Unities", label="tkm")
taxo_loc = ins("Taxonomies", label="Location administrative")

# --- A. licences et bases
lic_bafu = ins("Licences", name="Conditions BAFU:2026", licence_kind="open_with_conditions", requires_attribution=1, attribution_text="BAFU 2026", share_alike=0, read_by=u, read_at="2026-12-15")
lic_ei = ins("Licences", name="EULA ecoinvent", licence_kind="proprietary", requires_attribution=1, share_alike=0, read_by=u, read_at="2026-12-15")
ins("LicenceRights", licence=lic_bafu, channel="commercial_use", permission="forbidden", condition=None)
ins("LicenceRights", licence=lic_ei, channel="impact_results", permission="conditional", condition="sous forme statique (rapport)")
bio39 = ins("ExternalNomenclatures", name="biosphère ecoinvent (bw2io)", version="3.9", brightway_database_name="biosphere3")
bio_bafu = ins("ExternalNomenclatures", name="biosphère BAFU", version="2026")
bafu = ins("BackgroundDatabases", data_source=ds_bafu, system_model="unknown", licence=lic_bafu, biosphere=bio_bafu)
ms_bafu = ins("MappingSets", name="BAFU 2026 -> ecoinvent 3.9", version="0.1", source_nomenclature=bio_bafu, target_nomenclature=bio39, author="Maxime", status="published", created_at="2026-12-15")
imp = ins("BackgroundImports", background_database=bafu, importer="importeur BAFU::2026 de Maxime", brightway_database_name="bafu-2026",
          calc_biosphere=bio39, biosphere_mapping=ms_bafu, content_hash="a1b2", imported_by=noel, imported_at="2026-12-16", status="active")
d_mix = ins("BackgroundDatasets", background_database=bafu, external_id="BAFU-elec-QC", name="electricity, low voltage, QC", reference_product="electricity", unit=kwh, location=p["[Location = CA-QC]"])
d_hydro = ins("BackgroundDatasets", background_database=bafu, external_id="BAFU-elec-hydro", name="electricity, hydropower", reference_product="electricity", unit=kwh, location=p["[Location = CA-QC]"])
d_truck = ins("BackgroundDatasets", background_database=bafu, external_id="BAFU-truck", name="transport, lorry", reference_product="transport", unit=tkm, location=p["[Location = CA]"])
d_ei = ins("BackgroundDatasets", background_database=bafu, external_id="BAFU-ei-steel", name="steel (processus ecoinvent repris)", reference_product="steel", unit=kg, location=p["[Location = CA]"])
ei_db = ins("BackgroundDatabases", data_source=ins("data_sources", label="ecoinvent 3.8"), system_model="cutoff", licence=lic_ei, biosphere=bio39)
db.execute('UPDATE "BackgroundDatasets" SET embedded_from=? WHERE id=?', (ei_db, d_ei))

# --- B. flux élémentaires et méthode
co2 = ins("ExternalElementaryFlows", nomenclature=bio39, external_id="349b29d1", name="Carbon dioxide, fossil", compartment="air", unit="kg")
eau = ins("ExternalElementaryFlows", nomenclature=bio39, external_id="db4566b1", name="Water, river", compartment="natural resource", unit="m3")
ms_pol = ins("MappingSets", name="POLARIIS -> ecoinvent 3.9", version="0.1", target_nomenclature=bio39, author="Départ de Sentier", status="published", created_at="2026-12-15")
ins("ElementaryFlowMappings", mapping_set=ms_pol, source_profil=p["CO2 fossile air"], target_flow=co2, conversion_factor=1, match_type="exact")
ipcc = ins("ImpactMethods", name="IPCC", version="2021", variant="GWP100", source=ds_ipcc, calc_biosphere=bio39, biogenic_carbon_convention="neutral", has_regionalized_cfs=0, method_file_hash="c3d4")
gwp = ins("ImpactIndicators", impact_method=ipcc, name="climate change", unit="kg CO2-eq", level="midpoint", area_of_protection="none", brightway_key="('IPCC 2021', 'climate change', 'GWP100')")
ins("CharacterizationFactors", indicator=gwp, flow=co2, value=1.0)

# --- C. cadrage
masse = ins("Measures", label="Mass")
lib = ins("Libraries", name="Jus QC", version_label="v1", uf_measure=masse, status="draft", instantiation_mode="automatic", biogenic_carbon_modelling="neutral")
ins("LibraryBackgrounds", library=lib, background_database=bafu, priority=1)
ins("LibraryAcceptedLicences", library=lib, licence=lic_bafu)
ins("LibraryImpactMethods", library=lib, method_name="IPCC", variant="GWP100", is_required=1)
s0 = ins("LibrarySystems", library=lib, system_kind="canonical", label="canonique")
s1 = ins("LibrarySystems", library=lib, system_kind="variant", base_system=s0, label="jus pressé à l'électricité hydro")
run = ins("Runs", library=lib, trigger="initial", requested_by=u, status="finished", started_at="2026-12-16")

# --- D. résolution
la = {a: ins("LibraryActivities", library=lib, activity=act[a], state="allocated", last_run=run) for a in act}   # les instances
owner = {"jus.orange (input)": "production de jus", "jus.service (input)": "production de jus",
         "service.électricité (input)": "service de pressage – orange", "culture.transport (input)": "culture d'orange"}
n = {}
for a, f in [("culture d'orange", "orange (output culture)"), ("service de pressage – orange", "service (output)"), ("production de jus", "jus (output)")]:
    n[a] = ins("LibraryNodes", library_activity=la[a], reference_flow=fl[f], is_allocated=0, brightway_code=f"N-{act[a]}")
ins("LibraryDemands", library=lib, requested_profil=p["[FoodProduct = Orange juice]"], system=s0, resolved_node=n["production de jus"], is_published_fu=1, added_by_run=run, demanded_quantity=1.0)
ins("LibraryDemands", library=lib, requested_profil=p["[FoodProduct = Orange juice]"], system=s1, resolved_node=n["production de jus"], is_published_fu=1, added_by_run=run, constraints_note="électricité hydro pour le pressage")
for f, q, un in [("jus.orange (input)", 2.0, kg), ("jus.service (input)", 2.0, kg), ("service.électricité (input)", 0.05, kwh), ("culture.transport (input)", 0.05, tkm)]:
    ins("LibraryFlowResolutions", library_activity=la[owner[f]], flow=fl[f], unit=un, quantity=q, last_run=run)
L = lambda sy, f, **k: ins("LibraryLinks", library_activity=la[owner[f]], system=sy, flow=fl[f], last_run=run, **k)
L(s0, "jus.orange (input)", provider_node=n["culture d'orange"], provider_step="0", q_repr=1, link_origin="algorithm")
L(s0, "jus.service (input)", provider_node=n["service de pressage – orange"], provider_step="0", q_repr=1, link_origin="algorithm")
L(s0, "service.électricité (input)", provider_dataset=d_mix, provider_step="2", q_repr=1, link_origin="algorithm")
L(s0, "culture.transport (input)", provider_dataset=d_truck, provider_step="2", q_repr=1, link_origin="algorithm")
L(s1, "service.électricité (input)", provider_dataset=d_hydro, provider_step="2", q_repr=1, link_origin="guided")   # le seul lien remplacé
for nd in n.values():
    ins("NodeLicences", system=s0, node=nd, licence=lic_bafu, via_database=bafu)

# --- E. calculs et résultats
ic = ins("InventoryCalculations", library=lib, library_state_run=run, calc_biosphere=bio39, biosphere_mapping=ms_pol, export_checksum="e5f6",
         engine_versions="bw2data 4.8; bw2calc 4.2.0", fingerprint="FP-INV-1", is_recomputable=1, status="done", created_by=noel, created_at="2026-12-16")
ins("CalculationBackgrounds", inventory_calculation=ic, background_import=imp)
ia = ins("ImpactCalculations", inventory_calculation=ic, impact_method=ipcc, regionalization="none", contribution_coverage=0.95, contribution_min=20, contribution_max=500,
         fingerprint="FP-IMP-1", status="done", created_by=noel, created_at="2026-12-16")
R = lambda sy, nd, r1, r2: ins("NodeImpactResults", impact_calculation=ia, system=sy, node=n[nd], indicator=gwp, statistic="deterministic", cumulated=r1, direct=r2)
R(s0, "culture d'orange", 0.0348, 0.0298); R(s0, "service de pressage – orange", 0.0001, 0.0); R(s0, "production de jus", 0.0698, 0.0)
R(s1, "service de pressage – orange", 0.000025, 0.0); R(s1, "production de jus", 0.06965, 0.0)   # seulement l'aval du lien remplacé
ins("ProviderImpactResults", impact_calculation=ia, dataset=d_mix, indicator=gwp, statistic="deterministic", cumulated=0.002)
ins("CalculationDiagnostics", library=lib, inventory_calculation=ic, impact_calculation=ia, kind="flow_without_cf", severity="warning", external_flow=eau, amount=0.4, message="Water, river : aucun facteur dans IPCC 2021")
ins("CalculationArchives", inventory_calculation=ic, file_role="library_datapackage", path="archives/FP-INV-1/lib.zip", file_hash="h1")
ins("CalculationArchives", inventory_calculation=ic, impact_calculation=ia, file_role="method_datapackage", path="archives/FP-INV-1/ipcc.zip", file_hash="h2")

# --- Vérifications
q = lambda sql, *a: db.execute(sql, a).fetchall()
print("1. Liens effectifs du système S1 (variante = canonique, sauf les liens qu'elle remplace) :")
eff = q('''SELECT f.label, COALESCE(dn.name, nn.brightway_code) FROM "LibraryLinks" l
           JOIN "Flows" f ON f.id = l.flow
           LEFT JOIN "BackgroundDatasets" dn ON dn.id = l.provider_dataset LEFT JOIN "LibraryNodes" nn ON nn.id = l.provider_node
           WHERE l.system = ? OR (l.system = ? AND NOT EXISTS (SELECT 1 FROM "LibraryLinks" v WHERE v.system = ? AND v.library_activity = l.library_activity AND v.flow = l.flow))
           ORDER BY f.label''', s1, s0, s1)
for r in eff: print("     ", r)
print("2. R1 de chaque nœud dans S1, avec repli sur le canonique quand la ligne manque :")
for r in q('''SELECT nn.brightway_code, COALESCE(v.cumulated, c.cumulated), CASE WHEN v.id IS NULL THEN 'canonique' ELSE 'variante' END
              FROM "LibraryNodes" nn JOIN "NodeImpactResults" c ON c.node = nn.id AND c.system = ?
              LEFT JOIN "NodeImpactResults" v ON v.node = nn.id AND v.system = ? AND v.indicator = c.indicator AND v.statistic = c.statistic''', s0, s1):
    print("     ", r)
print("3. Jeux de données autorisés par les licences du cadrage :")
for r in q('''SELECT d.name, li.name FROM "BackgroundDatasets" d JOIN "BackgroundDatabases" b ON b.id = COALESCE(d.embedded_from, d.background_database)
              JOIN "Licences" li ON li.id = b.licence
              WHERE b.licence IN (SELECT licence FROM "LibraryAcceptedLicences" WHERE library = ?)''', lib): print("     ", r)
refus = q('''SELECT d.name FROM "BackgroundDatasets" d JOIN "BackgroundDatabases" b ON b.id = COALESCE(d.embedded_from, d.background_database)
             WHERE b.licence NOT IN (SELECT licence FROM "LibraryAcceptedLicences" WHERE library = ?)''', lib)
print("   refusé :", refus, "(processus ecoinvent repris dans une base sous licence ouverte)")
for label, fn in [("4. Doublon de résultat (même calcul, système, nœud, indicateur, statistique)", lambda: R(s0, "production de jus", 0.07, 0.0)),
                  ("5. Même calcul relancé (même empreinte)", lambda: ins("InventoryCalculations", library=lib, library_state_run=run, calc_biosphere=bio39, biosphere_mapping=ms_pol, export_checksum="e5f6", engine_versions="x", fingerprint="FP-INV-1", is_recomputable=1, status="done", created_by=noel, created_at="2026-12-17")),
                  ("6. Deux liens pour le même input dans le même système", lambda: L(s0, "jus.orange (input)", provider_dataset=d_truck, provider_step="3a", link_origin="algorithm")),
                  ("7. Valeur hors liste (statut « finished » pour un calcul)", lambda: ins("ImpactCalculations", inventory_calculation=ic, impact_method=ipcc, regionalization="none", contribution_coverage=0.95, contribution_min=20, contribution_max=500, fingerprint="FP-X", status="finished", created_by=noel, created_at="2026-12-17")),
                  ("8. Résultat rattaché à un nœud qui n'existe pas", lambda: ins("NodeImpactResults", impact_calculation=ia, system=s0, node=999, indicator=gwp, statistic="deterministic", cumulated=1, direct=0))]:
    try:
        fn(); print(label, ": ACCEPTÉ — problème")
    except sqlite3.IntegrityError as e:
        print(label, ": refusé par la base ✓ (", str(e)[:60], ")")

# --- 15/12 soir : les règles de cohérence entre la librairie et Activities / Flows
# activity_level simule ici le cran que l'algorithme DÉDUIT des clauses : ce n'est pas une colonne de l'UML
print("\nRègles ajoutées le 15/12 (Activities et Flows ne gardent que gen, gen+ et spécifiées) :")
for col in ["activity_level TEXT CHECK (activity_level IN ('generic','generic_plus','specified'))", "created_by_run INTEGER REFERENCES Runs(id)", "action TEXT", "output TEXT", "loc TEXT"]:
    db.execute(f'ALTER TABLE "Activities" ADD COLUMN {col}')
for col in ["anchor_activity INTEGER", "flow_direction TEXT", "flow_type TEXT", "flow_shadow TEXT", "flow_nature TEXT"]:
    db.execute(f'ALTER TABLE "Flows" ADD COLUMN {col}')
# deux contrôles que la base peut porter (déclencheurs) : un nœud sur une activité spécifiée et sur un de ses outputs de référence ;
# un lien seulement sur un input technosphère qui n'est pas un flux d'ombre
db.executescript('''
CREATE TRIGGER instance_rule BEFORE INSERT ON "LibraryActivities" BEGIN
  SELECT RAISE(ABORT, 'instance : activité non spécifiée') WHERE (SELECT activity_level FROM "Activities" WHERE id = NEW.activity) IS NOT 'specified';
END;
CREATE TRIGGER node_rule BEFORE INSERT ON "LibraryNodes" BEGIN
  SELECT RAISE(ABORT, 'nœud : flux qui n''est pas un output de référence de cette activité')
   WHERE NOT EXISTS (SELECT 1 FROM "Flows" WHERE id = NEW.reference_flow
                     AND anchor_activity = (SELECT activity FROM "LibraryActivities" WHERE id = NEW.library_activity)
                     AND flow_type IN ('reference product','co-product')
                     AND (flow_direction = 'output' OR flow_nature = 'waste'));
END;
CREATE TRIGGER link_rule BEFORE INSERT ON "LibraryLinks" BEGIN
  SELECT RAISE(ABORT, 'lien : pas un input technosphère hors flux d''ombre')
   WHERE NOT EXISTS (SELECT 1 FROM "Flows" WHERE id = NEW.flow AND flow_shadow = 'neither'
                     AND (flow_direction = 'input' OR flow_nature = 'waste'));
END;''')
gen = ins("Activities", label="pressage (gen)", activity_level="generic", action="Pressing", output="Juice", loc="GLO")
spe = ins("Activities", label="pressage orange QC (spécifiée par le run)", activity_level="specified", created_by_run=run, action="Pressing", output="Orange juice", loc="CA-QC")
f_gen = ins("Flows", label="jus (gen)", anchor_activity=gen, flow_direction="output", flow_type="reference product", flow_shadow="neither")
f_jus = ins("Flows", label="jus d'orange", anchor_activity=spe, flow_direction="output", flow_type="reference product", flow_shadow="neither")
f_peau = ins("Flows", label="peau (déchet)", anchor_activity=spe, flow_direction="output", flow_type="other", flow_shadow="neither", flow_nature="waste")
f_lav = ins("Flows", label="lavage (shadow input)", anchor_activity=spe, flow_direction="input", flow_type="other", flow_shadow="shadow_input")
la_spe = ins("LibraryActivities", library=lib, activity=spe, state="specified", last_run=run)
for label, fn in [("9. Instance d'une activité générique dans la librairie", lambda: ins("LibraryActivities", library=lib, activity=gen, state="specified", last_run=run)),
                  ("10. Nœud sur le déchet (peau) d'une activité spécifiée", lambda: ins("LibraryNodes", library_activity=la_spe, reference_flow=f_peau, is_allocated=0, brightway_code="X2")),
                  ("11. Lien sur un flux d'ombre (lavage)", lambda: ins("LibraryLinks", library_activity=la_spe, system=s0, flow=f_lav, provider_dataset=d_truck, provider_step="2", link_origin="algorithm", last_run=run))]:
    try:
        fn(); print(label, ": ACCEPTÉ — problème")
    except (sqlite3.IntegrityError, sqlite3.OperationalError, TypeError) as e:
        print(label, ": refusé ✓ (", str(e)[:70], ")")
ok = ins("LibraryNodes", library_activity=la_spe, reference_flow=f_jus, is_allocated=0, brightway_code="X3")
print("12. Nœud sur le jus d'orange de l'activité spécifiée : accepté ✓")
print("13. Activités créées par ce run, à relire :", q('SELECT label FROM "Activities" WHERE created_by_run = ?', run))
spe2 = ins("Activities", label="pressage orange QC (recréée par un autre run)", activity_level="specified", created_by_run=run, action="Pressing", output="Orange juice", loc="CA-QC")
print("14. Même activité spécifiée créée deux fois : ACCEPTÉE par la base. En MVP, c'est l'algorithme qui cherche une spécifiée identique avant d'en créer une (Lou, 18/12) ; une empreinte du contenu est repoussée en V2 →",
      q('SELECT COUNT(*) FROM "Activities" WHERE activity_level = \'specified\' AND action = \'Pressing\' AND output = \'Orange juice\' AND loc = \'CA-QC\'')[0][0], "lignes")

# déchets : la piste du 23/10 (non tranchée) — la peau part au compostage
compost = ins("Activities", label="compostage de peaux (spécifiée)", activity_level="specified", action="Composting", output="-", loc="CA-QC")
f_peau_in = ins("Flows", label="peau reçue (flux de référence, input)", anchor_activity=compost, flow_direction="input", flow_type="reference product", flow_shadow="neither", flow_nature="waste")
la_comp = ins("LibraryActivities", library=lib, activity=compost, state="specified", last_run=run)
n_comp = ins("LibraryNodes", library_activity=la_comp, reference_flow=f_peau_in, is_allocated=0, brightway_code="X4")
ins("LibraryLinks", library_activity=la_spe, system=s0, flow=f_peau, provider_node=n_comp, provider_step="1", link_origin="algorithm", last_run=run)
print("15. Peau (output de déchet) connectée au nœud de compostage, dont le flux de référence est un input : accepté ✓,"
      " à condition de corriger Flows.flow_type, qui impose aujourd'hui « Other » sur un input")

# --- 18/12 : deux instances d'une même activité spécifiée (🟢 Lou, 29/11 : dimensions héritées qui servent à une valeur)
print("\nInstances (règle du 29/11 : deux pressages de rendements différents sont deux instances) :")
db.execute('UPDATE "Activities" SET activity_level = \'specified\' WHERE id IN (%s)' % ",".join(str(v) for v in act.values()))
for f, a_, d, t in [("service (output)", "service de pressage – orange", "output", "reference product"),
                    ("jus.service (input)", "production de jus", "input", "other"),
                    ("orange (output culture)", "culture d'orange", "output", "reference product"),
                    ("jus.orange (input)", "production de jus", "input", "other"),
                    ("service.électricité (input)", "service de pressage – orange", "input", "other")]:
    db.execute('UPDATE "Flows" SET anchor_activity=?, flow_direction=?, flow_type=?, flow_shadow=\'neither\' WHERE id=?', (act[a_], d, t, fl[f]))
conv = ins("Profils", label="[ProductionSystem = conventional] (hérité)"); bio = ins("Profils", label="[ProductionSystem = organic] (hérité)")
db.execute('UPDATE "LibraryActivities" SET inherited_profile = ? WHERE id = ?', (conv, la["service de pressage – orange"]))
s2 = ins("LibrarySystems", library=lib, system_kind="variant", base_system=s0, label="oranges bio pour le pressage")
i2 = ins("LibraryActivities", library=lib, activity=act["service de pressage – orange"], inherited_profile=bio, state="allocated", last_run=run)
print("16. Deuxième instance du pressage (héritée : bio), dans la même librairie : acceptée ✓")
try:
    ins("LibraryActivities", library=lib, activity=act["service de pressage – orange"], inherited_profile=bio, state="allocated", last_run=run); print("    même instance deux fois : ACCEPTÉE — problème")
except sqlite3.IntegrityError: print("    la même instance deux fois : refusée ✓")
ins("LibraryActivities", library=lib, activity=act["culture d'orange"], state="allocated", last_run=run)
print("    piège : une deuxième instance SANS dimension héritée passe avec une unicité simple :",
      q('SELECT COUNT(*) FROM "LibraryActivities" WHERE activity = ? AND inherited_profile IS NULL', act["culture d'orange"])[0][0], "lignes")
db.execute('DELETE FROM "LibraryActivities" WHERE activity = ? AND id <> ?', (act["culture d'orange"], la["culture d'orange"]))
db.execute('CREATE UNIQUE INDEX uq_instance ON "LibraryActivities" (library, activity, COALESCE(inherited_profile, 0))')
try:
    ins("LibraryActivities", library=lib, activity=act["culture d'orange"], state="allocated", last_run=run); print("    avec l'index : ACCEPTÉE — problème")
except sqlite3.IntegrityError: print("    avec un index qui compte le vide comme une valeur : refusée ✓")
ins("LibraryFlowResolutions", library_activity=i2, flow=fl["service.électricité (input)"], unit=kwh, quantity=0.06, last_run=run)
print("17. Électricité du pressage : 0,05 kWh pour l'instance conventionnelle, 0,06 pour la bio, stockées côte à côte ✓",
      q('SELECT quantity FROM "LibraryFlowResolutions" WHERE flow = ? ORDER BY quantity', fl["service.électricité (input)"]))
n2 = ins("LibraryNodes", library_activity=i2, reference_flow=fl["service (output)"], is_allocated=0, brightway_code="N-pressage-bio")
L(s2, "jus.service (input)", provider_node=n2, provider_step="0", q_repr=1, link_origin="algorithm")            # le lien remplacé chez le consommateur
i_cb = ins("LibraryActivities", library=lib, activity=act["culture d'orange"], inherited_profile=bio, state="allocated", last_run=run)
n_cb = ins("LibraryNodes", library_activity=i_cb, reference_flow=fl["orange (output culture)"], is_allocated=0, brightway_code="N-culture-bio")
L(s2, "jus.orange (input)", provider_node=n_cb, provider_step="0", q_repr=1, link_origin="algorithm")              # et les oranges viennent de la culture bio
ins("LibraryLinks", library_activity=i2, system=s2, flow=fl["service.électricité (input)"], provider_dataset=d_mix, provider_step="2", q_repr=1, link_origin="algorithm", last_run=run)
print("18. Liens effectifs de la production de jus dans la variante « oranges bio » (oranges et service de pressage viennent des instances bio) :")
for r in q('''SELECT f.label, COALESCE(dn.name, nn.brightway_code) FROM "LibraryLinks" l JOIN "Flows" f ON f.id = l.flow
               LEFT JOIN "BackgroundDatasets" dn ON dn.id = l.provider_dataset LEFT JOIN "LibraryNodes" nn ON nn.id = l.provider_node
               WHERE l.library_activity = ? AND (l.system = ? OR (l.system = ? AND NOT EXISTS (SELECT 1 FROM "LibraryLinks" v WHERE v.system = ? AND v.library_activity = l.library_activity AND v.flow = l.flow)))
               ORDER BY f.label''', la["production de jus"], s2, s0, s2): print("     ", r)

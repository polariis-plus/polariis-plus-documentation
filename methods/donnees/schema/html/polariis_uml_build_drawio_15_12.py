# -*- coding: utf-8 -*-
"""Écrit un fichier draw.io avec les tables proposées, dans le style de l'UML POLARIIS (sans flèches)."""
import math
import xml.etree.ElementTree as ET
from polariis_uml_schema_spec_15_12 import T, ADDED_COLS, FIXES, REMOVED, ADDED_UNIQUE

W = 330               # largeur d'une table
CPL = 50              # caractères par ligne, environ, à cette largeur
GAP = 50
VIOLET = "#A680B8"
TABLE_STYLE = ("swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=30;horizontalStack=0;resizeParent=1;"
               "resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor={fill};")
ROW_STYLE = ("text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=4;spacingRight=4;overflow=hidden;"
             "points=[[0,0.5],[1,0.5]];portConstraint=eastwest;rotatable=0;whiteSpace=wrap;html=1;{extra}")
NOTE_STYLE = "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;fontStyle=2;fontColor=#666666;"
TITLE_STYLE = "text;html=1;whiteSpace=wrap;align=left;verticalAlign=middle;fontStyle=1;fontSize=18;"

mxfile = ET.Element("mxfile", host="Claude")
diagram = ET.SubElement(mxfile, "diagram", id="proposition-15-12", name="Proposition 15-12")
model = ET.SubElement(diagram, "mxGraphModel", dx="1400", dy="900", grid="1", gridSize="10", guides="1", tooltips="1", connect="1",
                      arrows="1", fold="1", page="0", pageScale="1", pageWidth="827", pageHeight="1169", math="0", shadow="0")
root = ET.SubElement(model, "root")
ET.SubElement(root, "mxCell", id="0"); ET.SubElement(root, "mxCell", id="1", parent="0")
nid = [0]
def new_id():
    nid[0] += 1; return f"p1512-{nid[0]}"

def text_cell(x, y, w, h, value, style):
    c = ET.SubElement(root, "mxCell", id=new_id(), value=value, style=style, vertex="1", parent="1")
    ET.SubElement(c, "mxGeometry", x=str(x), y=str(y), width=str(w), height=str(h), **{"as": "geometry"})

def row_height(txt):
    lines = max(1, math.ceil(len(txt) / CPL))
    return 30 if lines == 1 else 14 + 16 * lines

def table_cell(x, y, name, rows, fill=VIOLET):
    tid = new_id()
    heights = [row_height(r) for r, _ in rows]
    total = 30 + sum(heights)
    t = ET.SubElement(root, "mxCell", id=tid, value=name, style=TABLE_STYLE.format(fill=fill), vertex="1", parent="1")
    ET.SubElement(t, "mxGeometry", x=str(x), y=str(y), width=str(W), height=str(total), **{"as": "geometry"})
    yy = 30
    for (r, extra), h in zip(rows, heights):
        c = ET.SubElement(root, "mxCell", id=new_id(), value=r, style=ROW_STYLE.format(extra=extra), vertex="1", parent=tid)
        ET.SubElement(c, "mxGeometry", y=str(yy), width=str(W), height=str(h), **{"as": "geometry"})
        yy += h
    return total

def rows_of(t):
    rows = [(f'{x["name"]}{"*" if x["req"] else ""} : {x["typ"]}', "") for x in t["cols"]]
    for u in t["unique"]:
        rows.append(("UNIQUE (" + ", ".join(u) + ")", "fontStyle=2;fontColor=#666666;"))
    return rows

BLOCS = [("A", "A · Licences et bases externes"), ("B", "B · Flux élémentaires et méthodes"), ("C", "C · Cadrage de la librairie"),
         ("D", "D · Résolution (écrite par l'algorithme)"), ("E", "E · Calculs et résultats")]
NOTES = {"replaces": "Remplace la table existante : {}", "modified": "Table existante, à modifier : {}"}
REPLACED = {"BackgroundDatabases": "BackgroundDatabase", "InventoryCalculations": "Calculations (première moitié)",
            "NodeImpactResults": "OutputResults", "ImpactIndicators": "ImpactIndicator (renommée)"}

# en-tête
text_cell(0, -260, 1800, 40, "Proposition de Claude du 15/12/2026 — tables de la librairie, des calculs et des résultats (non tranchée). "
          "Tables en violet = à ajouter ou à modifier. Les flèches sont à tracer. Les lignes en italique gris sont les contraintes d'unicité.", TITLE_STYLE)
text_cell(0, -210, 1800, 60,
          "À retirer de l'UML : " + " · ".join(f"{n} ({why})" for n, why in REMOVED).replace("`", ""), NOTE_STYLE)
text_cell(0, -140, 1800, 40, "Corrections sur l'existant : " + " · ".join(f"{a} — {b}" for a, b in FIXES).replace("`", ""), NOTE_STYLE)

x = 0
col_tops = {}
for code, title in BLOCS:
    tabs = [t for t in T if t["bloc"] == code]
    # le bloc E est long : deux colonnes
    cols = [tabs] if code != "E" else [tabs[:4], tabs[4:]]
    text_cell(x, -60, W * len(cols) + GAP * (len(cols) - 1), 40, title, TITLE_STYLE)
    for col in cols:
        y = 0
        for t in col:
            if t["statut"] in NOTES:
                ref = REPLACED.get(t["name"], t["name"])
                if t["name"] == "InventoryCalculations": note = "Remplace la table existante Calculations, avec ImpactCalculations"
                elif t["name"] == "ImpactCalculations": note = "Remplace la table existante Calculations, avec InventoryCalculations"
                else: note = NOTES[t["statut"]].format(ref)
                text_cell(x, y, W, 30, note, NOTE_STYLE); y += 30
            y += table_cell(x, y, t["name"], rows_of(t)) + GAP
        x += W + GAP
    x += 40

# colonnes à ajouter à des tables existantes
y = 0
text_cell(x, -60, W, 40, "Tables existantes", TITLE_STYLE)
by_table = {}
for tab, col in ADDED_COLS: by_table.setdefault(tab, []).append(col)
for tab, cols in by_table.items():
    text_cell(x, y, W, 30, f"Colonnes à AJOUTER à la table existante {tab}", NOTE_STYLE); y += 30
    rows = [(f'{c["name"]}{"*" if c["req"] else ""} : {c["typ"]}', "") for c in cols]
    rows += [("UNIQUE (" + ", ".join(u) + ")", "fontStyle=2;fontColor=#666666;") for u in ADDED_UNIQUE.get(tab, [])]
    y += table_cell(x, y, f"{tab} (ajouts)", rows) + GAP

ET.indent(mxfile)
out = "PROPOSITION_tables_librairie_calculs_15-12.drawio"
ET.ElementTree(mxfile).write(out, encoding="utf-8", xml_declaration=False)
print(out, nid[0], "cellules")

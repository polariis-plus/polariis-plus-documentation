# -*- coding: utf-8 -*-
"""Écrit un fichier draw.io avec les tables proposées pour les projets, dans le style de l'UML POLARIIS (sans flèches)."""
import math
import xml.etree.ElementTree as ET
from polariis_uml_projets_spec_17_12 import T, ADDED_COLS, REMOVED_NOTES, BLOCS, CONTENT_TABLES

W, CPL, GAP = 330, 50, 50
VIOLET, GREY = "#A680B8", "#E6E6E6"
TABLE_STYLE = ("swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=30;horizontalStack=0;resizeParent=1;"
               "resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor={fill};")
ROW_STYLE = ("text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=4;spacingRight=4;overflow=hidden;"
             "points=[[0,0.5],[1,0.5]];portConstraint=eastwest;rotatable=0;whiteSpace=wrap;html=1;{extra}")
NOTE_STYLE = "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;fontStyle=2;fontColor=#666666;"
TITLE_STYLE = "text;html=1;whiteSpace=wrap;align=left;verticalAlign=middle;fontStyle=1;fontSize=18;"
mxfile = ET.Element("mxfile", host="Claude")
diagram = ET.SubElement(mxfile, "diagram", id="proposition-projets-17-12", name="Projets 17-12")
model = ET.SubElement(diagram, "mxGraphModel", dx="1400", dy="900", grid="1", gridSize="10", guides="1", tooltips="1", connect="1",
                      arrows="1", fold="1", page="0", pageScale="1", pageWidth="827", pageHeight="1169", math="0", shadow="0")
root = ET.SubElement(model, "root"); ET.SubElement(root, "mxCell", id="0"); ET.SubElement(root, "mxCell", id="1", parent="0")
nid = [0]
def new_id(): nid[0] += 1; return f"pr1712-{nid[0]}"
def text_cell(x, y, w, h, value, style):
    c = ET.SubElement(root, "mxCell", id=new_id(), value=value, style=style, vertex="1", parent="1")
    ET.SubElement(c, "mxGeometry", x=str(x), y=str(y), width=str(w), height=str(h), **{"as": "geometry"})
def row_height(txt):
    lines = max(1, math.ceil(len(txt) / CPL)); return 30 if lines == 1 else 14 + 16 * lines
def table_cell(x, y, name, rows, fill=VIOLET):
    tid = new_id(); heights = [row_height(r) for r, _ in rows]; total = 30 + sum(heights)
    t = ET.SubElement(root, "mxCell", id=tid, value=name, style=TABLE_STYLE.format(fill=fill), vertex="1", parent="1")
    ET.SubElement(t, "mxGeometry", x=str(x), y=str(y), width=str(W), height=str(total), **{"as": "geometry"})
    yy = 30
    for (r, extra), h in zip(rows, heights):
        c = ET.SubElement(root, "mxCell", id=new_id(), value=r, style=ROW_STYLE.format(extra=extra), vertex="1", parent=tid)
        ET.SubElement(c, "mxGeometry", y=str(yy), width=str(W), height=str(h), **{"as": "geometry"}); yy += h
    return total
def rows_of(t):
    rows = [(f'{x["name"]}{"*" if x["req"] else ""} : {x["typ"]}', "") for x in t["cols"]]
    rows += [("UNIQUE (" + ", ".join(u) + ")", "fontStyle=2;fontColor=#666666;") for u in t["unique"]]
    return rows
text_cell(0, -260, 1800, 40, "Proposition de Claude du 17/12/2026 — projets, partage et releases (non tranchée). Violet = à ajouter ou à modifier ; "
          "gris = hors MVP. Les flèches sont à tracer. Italique gris = contraintes d'unicité.", TITLE_STYLE)
text_cell(0, -210, 1800, 60, "À retirer : " + " · ".join(f"{a} ({b})" for a, b in REMOVED_NOTES).replace("`", ""), NOTE_STYLE)
text_cell(0, -140, 1800, 60, "Historique : chaque table de contenu a sa table d'historique générée par django-simple-history (une ligne par création, "
          "modification, suppression, avec l'auteur et la date). Une release note un instant ; lire un projet « en 2.4 », c'est lire ses tables à cet instant.", NOTE_STYLE)
x = 0
for code, title in BLOCS.items():
    tabs = [t for t in T if t["bloc"] == code]
    text_cell(x, -60, W, 40, f"{code} · {title}", TITLE_STYLE); y = 0
    for t in tabs:
        if t["statut"] == "modified":
            text_cell(x, y, W, 30, f"Table existante, à modifier : {t['name']}", NOTE_STYLE); y += 30
        y += table_cell(x, y, t["name"], rows_of(t), fill=GREY if code == "V" else VIOLET) + GAP
    x += W + GAP
text_cell(x, -60, W, 40, "Tables existantes", TITLE_STYLE); y = 0
by = {}
for tab, col in ADDED_COLS: by.setdefault(tab, []).append(col)
for tab, cols in by.items():
    label = tab if tab != "toutes les tables de contenu" else "toutes les tables de contenu : " + ", ".join(CONTENT_TABLES)
    text_cell(x, y, W, 30 if len(label) < 60 else 16 * math.ceil(len(label) / CPL) + 14, f"Colonnes à AJOUTER : {label}", NOTE_STYLE)
    y += 30 if len(label) < 60 else 16 * math.ceil(len(label) / CPL) + 14
    y += table_cell(x, y, "(ajouts)", [(f'{c["name"]}{"*" if c["req"] else ""} : {c["typ"]}', "") for c in cols]) + GAP
ET.indent(mxfile)
out = "PROPOSITION_tables_projets_17-12.drawio"
ET.ElementTree(mxfile).write(out, encoding="utf-8", xml_declaration=False)
print(out, nid[0], "cellules")

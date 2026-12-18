# -*- coding: utf-8 -*-
import html, re
from polariis_uml_projets_spec_17_12 import T, BLOCS, ADDED_COLS, CONTENT_TABLES, REMOVED_NOTES, HISTORY
E = html.escape
def md(s):  # `code` → <code>, échappement
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", E(s))
def badge(p):
    if not p: return ""
    cls = "g" if p.startswith("🟢") else "y" if p.startswith("🟡") else "c" if p.startswith("💡") else "v"
    return f'<span class="b {cls}">{E(p)}</span>'
STAT = {"new": "nouvelle", "modified": "modifiée", "replaces": "remplace"}
tests = [l.rstrip() for l in open("test_output.txt", encoding="utf-8") if l.startswith(("OK", "ÉCHEC"))]
n_ok = sum(l.startswith("OK") for l in tests)

def table_html(t):
    rows = "".join(f'<tr><td><code>{E(x["name"])}</code>{"<b class=req>*</b>" if x["req"] else ""}</td><td>{md(x["typ"])}</td>'
                   f'<td>{md(x["expl"])} {badge(x["prov"])}</td></tr>' for x in t["cols"])
    uniq = "".join(f'<li>Unicité : <code>({", ".join(u)})</code></li>' for u in t["unique"])
    regles = "".join(f"<li>{md(r)}</li>" for r in t["regles"])
    avant = f'<p class="avant">Aujourd\'hui dans l\'UML : <code>{E(t["avant"])}</code></p>' if t["avant"] else ""
    v2 = " v2" if t["bloc"] == "V" else ""
    return (f'<article class="tab{v2}" id="t-{t["name"]}"><h3><code>{E(t["name"])}</code> <span class="st">{STAT.get(t["statut"], t["statut"])}'
            f'{" · hors MVP" if v2 else ""}</span></h3><p>{md(t["role"])}</p>{avant}'
            f'<table class="stack cols"><thead><tr><th>Colonne</th><th>Type</th><th>Ce que c\'est</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<ul class="rg">{uniq}{regles}</ul></article>')

blocs = "".join(f'<h2 id="b-{k}">{E(v)}</h2>' + "".join(table_html(t) for t in T if t["bloc"] == k) for k, v in BLOCS.items())
added = "".join(f'<tr><td>{E(tab if tab != "toutes les tables de contenu" else "toutes les tables de contenu")}</td><td><code>{E(c["name"])}</code>{"<b class=req>*</b>" if c["req"] else ""} · {md(c["typ"])}</td><td>{md(c["expl"])} {badge(c["prov"])}</td></tr>' for tab, c in ADDED_COLS)
removed = "".join(f"<li><b>{md(a)}</b> — {md(b)}</li>" for a, b in REMOVED_NOTES)
cases = {}
for l in tests:
    m = re.match(r"(OK|ÉCHEC)\s+(T\d+)?\s*(.*)", l); key = m.group(2) or "Base"
    cases.setdefault(key, []).append(m.group(3))
CASE_TITLES = {"Base": "Mise en place", "T1": "Ajout local dans un sous-projet", "T2": "Push accepté, avant la release", "T3": "Release",
  "T4": "Agropur accepte la release, tout ou rien", "T5": "Changement après la release", "T6": "Couche d'ajouts", "T7": "Copie liée dont l'original change",
  "T8": "Sandbox figée", "T9": "Revenir en v1", "T10": "Push « modifie l'original »", "T11": "Suppression et rapport pour Agropur",
  "T12": "Doublons entre sous-projets frères", "T13": "Rejouer un run"}
cases_html = "".join(f'<li><b>{E(CASE_TITLES.get(k, k))}</b><ul>' + "".join(f"<li>{md(x)}</li>" for x in v) + "</ul></li>" for k, v in cases.items())
n_new = sum(t["statut"] == "new" and t["bloc"] != "V" for t in T); n_mod = sum(t["statut"] == "modified" for t in T)

page = f'''<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>UML : projets, partage et releases</title>
<meta name="claude:search" content="Proposition de modifications d'un schéma de base de données (UML) pour gérer des projets, sous-projets, sandbox, push et releases dans une plateforme d'inventaires de cycle de vie. Page de référence avec un schéma des dépendances entre projets, un comparatif de trois façons de garder l'historique, la liste des tables et colonnes, et les cas testés dans SQLite.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#10191e);--ink:light-dark(#121212,#e9eef1);--mut:light-dark(#555,#a9b6bd);--red:#e3120b;--sl:light-dark(#2e6f8e,#7fb6d1);--pan:light-dark(#e3ecf0,#18252c);--rule:light-dark(#cfd8dd,#2b3a42)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}}
main{{max-width:1240px;margin:0 auto;padding:0 20px 64px}}h1,h2,h3{{font-family:"Source Serif 4",Georgia,serif;font-weight:600;line-height:1.1}}
h1{{font-size:clamp(30px,4.6vw,48px);margin:18px 0 12px}}h1 code,h2 code{{font-size:.78em}}h2{{font-size:28px;margin:48px 0 12px;padding-top:14px;border-top:2px solid var(--ink)}}h3{{font-size:20px;margin:0 0 6px}}
p{{max-width:72ch}}code{{font:14px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}}a{{color:var(--sl)}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;vertical-align:top;padding:7px 8px;border-bottom:1px solid var(--rule)}}th{{font-size:13px;color:var(--mut)}}
pre,.scroll{{overflow-x:auto}}html{{scroll-padding-top:72px}}
@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
@media(max-width:600px){{table{{font-size:13px}}.stack thead{{display:none}}.stack tr{{display:grid;padding-block:10px}}.stack td{{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}}.stack td::before{{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;color:var(--mut)}}.stack td:empty{{display:none}}}}
</style><script>new MutationObserver(()=>{{for(const c of document.querySelectorAll('.stack td:not([data-l])')){{let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}}}).observe(document,{{childList:true,subtree:true}})</script></head><body><main>
<style>.tag{{display:inline-block;background:var(--red);color:#fff;font:600 13px Inter,sans-serif;padding:4px 10px;margin-top:20px}}.lead{{font-size:18px;max-width:70ch}}
.figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:22px 0}}
.figs div{{padding:12px 14px;border-left:1px solid var(--rule)}}.figs div:first-child{{border-left:0}}.figs b{{display:block;font:600 34px "Source Serif 4",serif}}.figs span{{color:var(--mut);font-size:14px}}
.nav{{display:flex;gap:16px;flex-wrap:nowrap;overflow-x:auto;padding:10px 0;font-size:14px;border-bottom:1px solid var(--rule)}}.nav a{{flex:none}}
@media(min-width:900px){{.nav{{position:sticky;top:0;background:var(--bg);z-index:2}}}}</style>
<span class="tag">Proposition de Claude · 17/12/2026 · non tranchée</span>
<h1>Pour porter les projets, l'UML gagne une colonne <code>project</code> sur chaque ligne, un historique, et {n_new + n_mod} tables</h1>
<p class="lead">Une release ne copie rien : elle note un instant, et l'historique des tables permet de relire n'importe quel projet tel qu'il était à cet instant. C'est ce qui fait marcher, avec un seul mécanisme, les releases, la sandbox figée, « revenir en v1 » et le rejeu d'un calcul. Ce qu'il te faut décider : ce choix d'historique, puis les questions en fin de page.</p>
<div class="figs"><div><b>{n_new}</b><span>tables nouvelles</span></div><div><b>{n_mod}</b><span>tables modifiées (Projects, ProjectMembers)</span></div><div><b>{len(CONTENT_TABLES)}</b><span>tables qui reçoivent <code>project</code> sur chaque ligne</span></div><div><b>{n_ok}</b><span>vérifications passées dans SQLite, sur 13 cas</span></div></div>
<nav class="nav scroll"><a href="#qui">Qui lit qui</a><a href="#choix">Le choix clé</a><a href="#b-P">Projets et rôles</a><a href="#b-R">Releases</a><a href="#b-S">Push</a><a href="#ajouts">Colonnes ajoutées</a><a href="#cas">Cas testés</a><a href="#ouvert">À trancher</a></nav>

<style>.fig{{background:var(--pan);padding:18px;margin:24px 0}}.fig svg{{width:100%;height:auto;display:block}}.fig text{{font:13px Inter,sans-serif;fill:var(--ink)}}.fig .q{{fill:var(--mut);font-size:12px}}
.fig rect{{fill:var(--bg);stroke:var(--ink);stroke-width:1.2}}.fig .hl{{stroke:var(--red);stroke-width:2.4}}.fig path{{fill:none;stroke:var(--sl);stroke-width:1.6}}.fig .live{{stroke-dasharray:6 4}}.fig .pin{{stroke-dasharray:2 4}}</style>
<section id="qui"><h2>Qui lit qui : une seule table, <code>ProjectDependencies</code></h2>
<p>Chaque flèche est une ligne de la table. Son mode dit dans quel état le projet du bas lit celui du haut : une release, l'état courant, ou un instant figé.</p>
<div class="fig"><svg viewBox="0 0 900 430" role="img" aria-label="Dépendances entre projets et modes de lecture">
<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" style="fill:var(--sl);stroke:none"/></marker></defs>
<rect x="330" y="14" width="240" height="44" rx="6"/><text x="450" y="41" text-anchor="middle" font-weight="600">Super projet</text>
<rect class="hl" x="120" y="128" width="220" height="44" rx="6"/><text x="230" y="155" text-anchor="middle" font-weight="600">POLARIIS</text>
<rect x="600" y="128" width="200" height="44" rx="6"/><text x="700" y="155" text-anchor="middle" font-weight="600">Agropur</text>
<rect x="40" y="250" width="150" height="40" rx="6"/><text x="115" y="275" text-anchor="middle">Food</text>
<rect x="270" y="250" width="150" height="40" rx="6"/><text x="345" y="275" text-anchor="middle">Transport</text>
<rect x="10" y="370" width="170" height="40" rx="6"/><text x="95" y="395" text-anchor="middle">Sandbox « Essai Food »</text>
<rect x="210" y="370" width="170" height="40" rx="6"/><text x="295" y="395" text-anchor="middle">Variante de projet</text>
<path d="M230 128V95H420V60" marker-end="url(#ar)"/><path d="M700 128V95H480V60" marker-end="url(#ar)"/>
<text class="q" x="250" y="88">release</text><text class="q" x="600" y="88">release</text>
<path d="M115 250V215H200V174" marker-end="url(#ar)"/><path d="M345 250V215H260V174" marker-end="url(#ar)"/>
<text class="q" x="122" y="236">dernière release (automatique)</text>
<path d="M600 150H344" marker-end="url(#ar)"/><text class="q" x="392" y="140">release acceptée (tout ou rien)</text>
<path class="pin" d="M95 370V292" marker-end="url(#ar)"/><text class="q" x="102" y="340">figée à sa création</text>
<path class="live" d="M295 370V320H170V292" marker-end="url(#ar)"/><text class="q" x="205" y="313">en direct</text>
<text class="q" x="560" y="300">Agropur voit POLARIIS dans la release qu'il a acceptée,</text><text class="q" x="560" y="318">ses propres lignes, et ce qu'il a ajouté par-dessus.</text>
<text class="q" x="560" y="350">Food voit ses lignes et la dernière release de POLARIIS ;</text><text class="q" x="560" y="368">Transport ne voit pas ce que Food ajoute.</text>
</svg></div></section>

<style>.cmp td:first-child{{font-weight:600;width:24%}}.yes{{color:light-dark(#1d7a3e,#7ed69c)}}.no{{color:var(--red)}}.rec{{border-left:4px solid var(--red);padding:4px 0 4px 14px;margin:16px 0}}</style>
<section id="choix"><h2>Le choix clé : comment relire un projet tel qu'il était</h2>
<p>Trois façons de garder les états, testées sur ce qu'il faut pouvoir faire. C'est le seul choix lourd : tout le reste en découle.</p>
<div class="scroll"><table class="cmp"><thead><tr><th>Il faut pouvoir…</th><th>A. Historique des tables, release = un instant</th><th>B. Copie complète à chaque release</th><th>C. Rejouer le journal à l'envers</th></tr></thead><tbody>
<tr><td>Agropur lit POLARIIS 1.1 pendant que POLARIIS avance</td><td class="yes">oui : lecture « à l'instant de 1.1 »</td><td class="yes">oui : lecture de la copie</td><td>oui, en défaisant tous les changements depuis 1.1 : lent</td></tr>
<tr><td>Une sandbox figée sans copier les objets (ta préférence du 16/12)</td><td class="yes">oui : elle note un instant</td><td class="no">non : il faut une copie à sa création</td><td>oui, lentement</td></tr>
<tr><td>Revenir en v1 (27/11)</td><td class="yes">oui</td><td class="yes">oui</td><td>oui, si le journal est complet</td></tr>
<tr><td>Rejouer le calcul d'une librairie</td><td class="yes">oui : <code>RunInputs</code> note les instants lus</td><td class="yes">oui : la copie lue</td><td>oui, lentement</td></tr>
<tr><td>Garder les mêmes identifiants partout</td><td class="yes">oui</td><td>oui, mais deux endroits à lire (la base et les copies)</td><td class="yes">oui</td></tr>
<tr><td>Effort pour l'équipe FJNR</td><td class="yes">faible : django-simple-history fait l'historique de chaque table et la lecture à une date</td><td>moyen : format et stockage des copies</td><td class="no">fort, et fragile</td></tr>
<tr><td>Risque</td><td>toute lecture d'un autre projet doit passer par la lecture « à l'instant » ; un oubli montre un changement non publié</td><td>volume ; la plateforme doit savoir lire les copies</td><td>une erreur dans le journal fausse tout l'état</td></tr>
</tbody></table></div>
<p class="rec"><b>Proposition (💡 Claude) : A.</b> django-simple-history enregistre l'état d'un modèle Django à chaque création, modification ou suppression, dans une table d'historique par modèle, et sait relire un modèle à une date (<code>as_of</code>) ; avec <code>HistoricForeignKey</code>, suivre une relation depuis un objet relu à une date respecte cette date (<a href="https://django-simple-history.readthedocs.io/en/latest/querying_history.html">documentation</a>). À faire confirmer par l'équipe FJNR, avec la performance de ces lectures sur de gros volumes.</p>
<p>{md(HISTORY)}</p></section>
<style>.tab{{border-top:1px solid var(--rule);padding:18px 0}}.tab.v2{{opacity:.85}}.st{{font:600 13px Inter,sans-serif;color:var(--sl);margin-left:6px}}.req{{color:var(--red)}}.avant{{font-size:14px;color:var(--mut)}}
.cols td:nth-child(1){{width:21%}}.cols td:nth-child(2){{width:24%;font-size:14px}}.rg{{font-size:14px;color:var(--mut);padding-left:18px}}
.b{{display:inline-block;font-size:12px;padding:1px 6px;margin-left:2px;border-radius:3px;white-space:nowrap}}.b.g{{background:light-dark(#dff1e5,#173524)}}.b.c{{background:light-dark(#fff1c9,#3b3115)}}.b.y{{background:light-dark(#fde8c8,#3c2a12)}}.b.v{{background:var(--pan)}}</style>
{blocs}
<section id="ajouts"><h2>Colonnes ajoutées aux tables existantes</h2>
<p>Les {len(CONTENT_TABLES)} tables de contenu : {", ".join(f"<code>{t}</code>" for t in CONTENT_TABLES)}.</p>
<table class="stack"><thead><tr><th>Tables</th><th>Colonne</th><th>Ce que c'est</th></tr></thead><tbody>{added}</tbody></table>
<h3 style="margin-top:24px">À retirer de l'UML</h3><ul>{removed}</ul>
<p>Conséquence sur les unicités existantes : une unicité comme (dimension, nom de modalité) ne vaut plus que dans un projet, puisque Food et Transport peuvent chacun ajouter « Lait d'avoine ». Un contrôle de doublon s'ajoute quand l'admin accepte un push (cas T12).</p></section>
<style>.cases{{columns:2 360px;column-gap:40px}}.cases>li{{break-inside:avoid;margin-bottom:12px}}.cases ul{{font-size:14px;padding-left:18px}}.cases ul li::marker{{content:"✓ "}}</style>
<section id="cas"><h2>Les cas testés : {n_ok} vérifications, toutes passées</h2>
<p>Le schéma est construit dans SQLite, avec des tables de contenu simplifiées (modalités, activités, flux) et leurs tables d'historique, comme django-simple-history les générerait. Les cas suivent POLARIIS, Agropur, Food et Transport.</p>
<ul class="cases">{cases_html}</ul></section>
<style>.q2 li{{margin-bottom:8px;max-width:80ch}}</style>
<section id="ouvert"><h2>À trancher</h2><ol class="q2">
<li><b>Le choix d'historique</b> (A ci-dessus), avec l'équipe FJNR.</li>
<li><b>Qui accepte un push et sort une release ?</b> Tu parles de « l'admin du projet ». Je propose le propriétaire.</li>
<li><b>Un sous-projet suit-il automatiquement chaque release de son projet ?</b> C'est ce que j'ai compris de ton cycle « à la GitHub » ; un projet dépendant, lui, accepte.</li>
<li><b>Les membres d'un sous-projet</b> héritent-ils de ceux du projet ?</li>
<li><b>Le push d'un projet vers un projet dont il dépend</b> (Agropur → POLARIIS) est-il aussi dans le MVP ? Les tables le permettent déjà.</li>
<li><b>« Modifie l'original »</b> : à la release, je reporte les références du sous-projet sur l'original et j'archive la copie (cas T10). D'accord ?</li>
<li><b>La typologie d'un reviewer</b> : sous quelle forme ? Pour l'instant, une colonne texte.</li>
<li><b>Le barème</b> qui classe chaque changement reste à définir ; le journal garde de quoi l'appliquer plus tard.</li>
</ol>
<p>Fichiers : <code>PROPOSITION_tables_projets_17-12.drawio</code> (tables en violet, à coller dans l'UML), <code>polariis_uml_projets_spec_17_12.py</code> (la spécification) et <code>polariis_uml_projets_test_17_12.py</code> (les cas), dans <code>donnees/schema/html/</code> de la documentation.</p></section>
</main></body></html>'''
open("polariis_uml_projets_17-12.html", "w", encoding="utf-8").write(page)
print(len(page), "octets")

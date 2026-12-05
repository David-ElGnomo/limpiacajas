"""Genera data/champions.json: regulación vigente, Pokémon legales, Roster Ranch,
regalos y Pokémon solo por transferencia. Fuente: Serebii (+ Showdown y PokéAPI para nombres)."""
import html as htmlmod
import json
import re
from datetime import date, datetime

from comun import descargar, guardar_json, to_id, texto_plano

SEREBII = "https://www.serebii.net/pokemonchampions/"
HORAS_SEREBII = 20          # las páginas de Serebii se piden como mucho una vez al día
SIEMPRE = float("inf")

MESES = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}

# Texto entre paréntesis de Serebii -> forma de Showdown ("" = forma base)
FORMAS = {
    "Male": "", "Female": "F",
    "Midday Form": "", "Midnight Form": "Midnight", "Dusk Form": "Dusk",
    "Amped Form": "", "Low-Key Form": "Low-Key",
    "Curly Form": "", "Droopy Form": "Droopy", "Stretchy Form": "Stretchy",
    "Medium Variety": "", "Average Size": "", "Small Variety": "Small", "Large Variety": "Large",
    "Jumbo Variety": "Super", "Super Size": "Super",
    "Family of Three": "", "Family of Four": "Four",
    "Green Plumage": "", "Blue Plumage": "Blue", "Yellow Plumage": "Yellow", "White Plumage": "White",
    "Unremarkable Form": "", "Masterpiece Form": "Masterpiece",
    "Phony Form": "", "Authentic Form": "Antique", "Antique Form": "Antique",
    "Eternal Flower": "Eternal",
}
REGIONES = {"Alolan": "Alola", "Galarian": "Galar", "Hisuian": "Hisui", "Paldean": "Paldea"}
TAUROS = {"": "Paldea-Combat", "Combat Breed": "Paldea-Combat", "Blaze Breed": "Paldea-Blaze",
          "Aqua Breed": "Paldea-Aqua"}

# Nombre en español de cada forma (los de la especie vienen de PokéAPI)
FORMAS_ES = {
    "Alola": "de Alola", "Galar": "de Galar", "Hisui": "de Hisui", "Paldea": "de Paldea",
    "Paldea-Combat": "de Paldea (combatiente)", "Paldea-Blaze": "de Paldea (ardiente)",
    "Paldea-Aqua": "de Paldea (acuática)", "F": "♀",
    "Heat": "Calor", "Wash": "Lavado", "Frost": "Frío", "Fan": "Ventilador", "Mow": "Corte",
    "Midnight": "Nocturna", "Dusk": "Crepuscular", "Low-Key": "Grave",
    "Droopy": "Lánguida", "Stretchy": "Estirada",
    "Small": "Pequeño", "Large": "Grande", "Super": "Enorme",
    "Four": "familia de cuatro", "Blue": "plumaje azul", "Yellow": "plumaje amarillo",
    "White": "plumaje blanco", "Masterpiece": "Exquisita", "Antique": "Genuina",
    "Eternal": "Flor Eterna",
}


def fecha(texto):
    """'December 2nd 2026' o '2 December 2026' -> date"""
    t = re.sub(r"(\d+)(st|nd|rd|th)", r"\1", texto.strip())
    for fmt in ("%B %d %Y", "%d %B %Y"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    return None


def rango_fechas(texto):
    m = re.search(r"([A-Z][a-z]+ \d+(?:st|nd|rd|th)? \d{4})\s*-\s*([A-Z][a-z]+ \d+(?:st|nd|rd|th)? \d{4})", texto)
    if not m:
        return None, None
    return fecha(m.group(1)), fecha(m.group(2))


class Traductor:
    """Convierte nombres de Serebii en ids de Showdown y añade nombres en español."""

    def __init__(self):
        self.dex = json.loads(descargar("https://play.pokemonshowdown.com/data/pokedex.json", 24 * 7))
        csv = descargar("https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_species_names.csv", SIEMPRE)
        self.es = {}
        for linea in csv.splitlines()[1:]:
            partes = linea.split(",")
            if len(partes) >= 3 and partes[1] == "7":
                self.es[int(partes[0])] = partes[2]
        self.sin_traducir = []

    def id_caja(self, nombre):
        """Nombre de Serebii -> (id Showdown de la forma 'de caja', es_mega). None si no se reconoce."""
        n = nombre.strip().replace("’", "'")
        mega = n.startswith("Mega ")
        if mega:
            n = n[5:]
        m = re.match(r"^(.*?)\s*\((.+)\)$", n)
        q = m.group(2).strip() if m else ""
        base = m.group(1).strip() if m else n
        if mega:
            base = re.sub(r" [XYZ]$", "", base)
        forma = None
        primera = base.split(" ")[0]
        if primera in REGIONES:
            base = base[len(primera) + 1:]
            forma = TAUROS.get(q) if base == "Tauros" else REGIONES[primera]
        elif base.endswith(" Rotom"):
            forma, base = base.split(" ")[0], "Rotom"
        elif q:
            forma = FORMAS.get(q)
            if forma is None:
                ent = self.dex.get(to_id(base), {})
                if ent.get("cosmeticFormes") or q.endswith("Flower") or q.endswith("Pattern") or "Cream" in q \
                        or "Swirl" in q or q.endswith("Trim"):
                    forma = ""  # forma solo estética: cuenta como la base
        else:
            forma = ""
        if forma is None:
            self.sin_traducir.append(nombre)
            return None, mega
        pid = to_id(base + forma)
        if pid not in self.dex:
            self.sin_traducir.append(nombre)
            return None, mega
        return pid, mega

    def info(self, pid):
        e = self.dex[pid]
        forma = e.get("forme", "")
        base = e.get("baseSpecies", e["name"])
        nombre_es = self.es.get(e["num"], base)
        if forma:
            nombre_es += " " + FORMAS_ES.get(forma, forma)
        elif any(o.endswith("-F") for o in e.get("otherFormes", []) or []):
            nombre_es += " ♂"
        sprite = to_id(base) + ("-" + to_id(forma) if forma else "")
        return {
            "id": pid, "num": e["num"], "en": e["name"], "es": nombre_es,
            "tipos": e["types"], "sprite": sprite,
            "evoType": e.get("evoType"), "prevo": to_id(e["prevo"]) if e.get("prevo") else None,
        }


SLUG = r"([a-z0-9.'%-]+)"  # p. ej. mr.mime, farfetch'd, kommo-o


def filas_pokemon(html):
    """Lista de (nombre, slug) de los enlaces a la Pokédex de Champions, en orden y sin repetir seguidos."""
    res = []
    for slug, nombre in re.findall(r'<a href="/pokedex-champions/' + SLUG + r'/?">(?:<u>)?([^<]+?)(?:</u>)?(?:<br|</a>)', html):
        nombre = nombre.strip()
        if not res or res[-1] != (nombre, slug):
            res.append((nombre, slug))
    return res


# Sufijo del icono de Serebii (p. ej. 026-a.png) -> nombre con forma, porque en las listas de
# regulación el texto solo dice "Raichu" y la forma va en la imagen.
SUFIJOS = {
    "a": "Alolan {n}", "g": "Galarian {n}", "h": "Hisuian {n}",
    "e": "{n} (Eternal Flower)", "f": "{n} (Female)", "l": "{n} (Low-Key Form)",
    "d": "{n} (Droopy Form)", "s": "{n} (Stretchy Form)",
    "md": "Mega {n} (Droopy Form)", "ms": "Mega {n} (Stretchy Form)",
}
SUFIJOS_TAUROS = {"p": "Paldean Tauros", "b": "Paldean Tauros (Blaze Breed)", "a": "Paldean Tauros (Aqua Breed)"}


def filas_regulacion(html):
    """Como filas_pokemon, pero usa el icono para saber la forma (regional, hembra...)."""
    res = []
    patron = r'icon/(\d+)(?:-([a-z]+))?\.png.*?<a href="/pokedex-champions/' + SLUG + r'/?">([^<]+?)(?:<br|</a>)'
    for num, suf, slug, nombre in re.findall(patron, html, flags=re.S):
        nombre = nombre.strip()
        if suf and not nombre.startswith("Mega "):
            plantilla = SUFIJOS_TAUROS.get(suf) if num == "128" else SUFIJOS.get(suf)
            if plantilla:
                nombre = plantilla.format(n=nombre)
        res.append((nombre, slug))
    return res


def seccion(html, inicio, fines):
    i = html.find(inicio)
    if i < 0:
        return ""
    j = min([k for k in (html.find(f, i + len(inicio)) for f in fines) if k > 0] or [len(html)])
    return html[i:j]


def main():
    hoy = date.today()
    tr = Traductor()
    print("Regulaciones...")
    portada = descargar(SEREBII + "rankedbattle.shtml", HORAS_SEREBII)
    regs = []
    for url, nombre, dur in re.findall(r'<a href="(rankedbattle/regulation[^"]+)"><u>Regulation ([^<]+)</u></a></td><td class="fooinfo">([^<]+)</td>', portada):
        ini, fin = rango_fechas(dur)
        regs.append({"nombre": nombre.strip(), "url": url, "inicio": ini, "fin": fin})
    temporadas = []
    for nombre, reg, dur in re.findall(r'<u>Season ([^<]+)<br\s*/>Regulation ([^<]+)</u></a></td><td class="fooinfo">([^<]+)</td>', portada):
        ini, fin = rango_fechas(dur)
        temporadas.append({"nombre": nombre.strip(), "regulacion": reg.strip(), "inicio": ini, "fin": fin})
    regs.sort(key=lambda r: r["inicio"])
    actual = [r for r in regs if r["inicio"] <= hoy and (r["fin"] is None or hoy < r["fin"])]
    actual = actual[-1] if actual else regs[-1]
    temp_actual = next((t for t in temporadas if t["inicio"] <= hoy < t["fin"]), None)
    print(f"  Regulación vigente: {actual['nombre']} ({actual['inicio']} -> {actual['fin']})")

    # Legales = suma de "Newly Useable" de todas las regulaciones hasta la vigente (son acumulativas)
    legales, megas, slugs, origen_legal = {}, {}, {}, {}
    for r in regs:
        if r["inicio"] > actual["inicio"]:
            continue
        html = descargar(SEREBII + r["url"], HORAS_SEREBII)
        sec = seccion(html, "Newly Useable Pok", ["Newly Added Items", "Useable Moves"])
        for nombre, slug in filas_regulacion(sec):
            pid, es_mega = tr.id_caja(nombre)
            if not pid:
                continue
            slugs[pid] = slug
            origen_legal.setdefault(pid, r["nombre"])
            legales[pid] = True
            if es_mega:
                megas.setdefault(pid, [])
                if nombre not in megas[pid]:
                    megas[pid].append(nombre)

    # Lista completa de Pokémon de Champions (para comprobar y para los no legales)
    disponibles = {}
    for nombre, slug in filas_pokemon(descargar(SEREBII + "pokemon.shtml", HORAS_SEREBII)):
        pid, es_mega = tr.id_caja(nombre)
        if pid:
            slugs.setdefault(pid, slug)
            disponibles[pid] = True

    print("Roster Ranch...")
    indice = descargar(SEREBII + "recruit.shtml", HORAS_SEREBII)
    rosters = []
    for url, nombre in dict.fromkeys(re.findall(r'<a href="(recruit/[^"]+\.shtml)"><u>([^<]+)', indice)):
        html = descargar(SEREBII + url, HORAS_SEREBII)
        ini, fin = rango_fechas(" ".join(texto_plano(html)))
        activo = ini is not None and ini <= hoy and (fin is None or hoy < fin)
        corte = html.find("Stat Alignment")
        normales = filas_pokemon(html[:corte] if corte > 0 else html)
        especiales = filas_pokemon(html[corte:]) if corte > 0 else []
        rosters.append({"nombre": nombre.strip(), "inicio": ini, "fin": fin, "activo": activo,
                        "regular": nombre.startswith("Regular"),
                        "normales": normales, "especiales": especiales})

    ranch = {}
    for r in rosters:
        if not r["activo"]:
            continue
        for lista, tipo in ((r["normales"], "normal"), (r["especiales"], "especial")):
            for nombre, slug in lista:
                pid, _ = tr.id_caja(nombre)
                if not pid:
                    continue
                tipo_final = tipo if r["regular"] else "evento"
                ranch.setdefault(pid, []).append({"roster": r["nombre"], "tipo": tipo_final,
                                                  "hasta": r["fin"].isoformat() if r["fin"] else None})

    print("Regalos y solo transferencia...")
    regalos = {}
    gift_html = descargar(SEREBII + "giftpokemon.shtml", HORAS_SEREBII)
    for bloque in gift_html.split('<table class="eventpoke">')[1:]:
        m = re.search(r'class="pkmn"><a href="/pokedex-champions/[^"]+"><img [^>]*alt="([^"]+)"', bloque)
        if not m:
            continue
        pid, _ = tr.id_caja(m.group(1))
        desc = re.search(r"Description</td><td>([^<]+)", bloque)
        fechas = re.findall(r"\b(\d{1,2} [A-Z][a-z]+ \d{4})\b", bloque)
        if pid:
            regalos.setdefault(pid, []).append({
                "evento": htmlmod.unescape(desc.group(1).strip()) if desc else "Regalo",
                "desde": fecha(fechas[0]).isoformat() if fechas else None,
                "hasta": fecha(fechas[1]).isoformat() if len(fechas) > 1 else None})
    solo_transfer = set()
    tr_html = descargar(SEREBII + "transferonly.shtml", HORAS_SEREBII)
    for nombre, slug in filas_pokemon(tr_html):
        pid, _ = tr.id_caja(nombre)
        if pid:
            solo_transfer.add(pid)

    # Formas no regionales que Serebii no lista aparte (Rotom Calor, Lycanroc nocturno, Basculegion ♀...):
    # se dan por legales si la forma base lo es, y se marca como supuesto.
    supuestos = set()
    for pid in set(disponibles) | set(ranch):
        e = tr.dex[pid]
        forma = e.get("forme", "")
        if pid in legales or not forma or forma.split("-")[0] in ("Alola", "Galar", "Hisui", "Paldea"):
            continue
        if to_id(e["baseSpecies"]) in legales:
            legales[pid] = True
            origen_legal[pid] = origen_legal.get(to_id(e["baseSpecies"]))
            supuestos.add(pid)

    pokemon = []
    for pid in sorted(set(disponibles) | set(legales) | set(ranch), key=lambda p: (tr.dex[p]["num"], p)):
        d = tr.info(pid)
        d.update({
            "slug": slugs.get(pid) or slugs.get(to_id(tr.dex[pid].get("baseSpecies", ""))),
            "legal": pid in legales,
            "legalSupuesto": pid in supuestos,
            "legalDesde": origen_legal.get(pid),
            "megas": megas.get(pid, []),
            "ranch": ranch.get(pid, []),
            "regalos": regalos.get(pid, []),
            "soloTransferencia": pid in solo_transfer and pid not in ranch,
        })
        pokemon.append(d)

    iso = lambda d: d.isoformat() if d else None
    salida = {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "fuente": "Serebii.net (pokemonchampions), nombres: Showdown + PokéAPI",
        "regulacion": {"nombre": actual["nombre"], "inicio": iso(actual["inicio"]), "fin": iso(actual["fin"])},
        "temporada": temp_actual and {"nombre": temp_actual["nombre"], "inicio": iso(temp_actual["inicio"]), "fin": iso(temp_actual["fin"])},
        "rosters": [{"nombre": r["nombre"], "inicio": iso(r["inicio"]), "fin": iso(r["fin"]), "activo": r["activo"]} for r in rosters],
        "pokemon": pokemon,
    }
    guardar_json("champions.json", salida)
    no_legales_disp = sorted(set(disponibles) - set(legales))
    legales_no_disp = sorted(set(legales) - set(disponibles))
    print(f"  {len(pokemon)} Pokémon, {len(legales)} legales en {actual['nombre']}, "
          f"{sum(1 for p in pokemon if p['ranch'])} en el Roster Ranch activo")
    return {
        "sin_traducir": sorted(set(tr.sin_traducir)),
        "disponibles_no_legales": no_legales_disp,
        "legales_no_en_lista_general": legales_no_disp,
        "legalidad_supuesta_por_forma_base": sorted(supuestos),
        "no_legales": sorted(p["id"] for p in pokemon if not p["legal"]),
    }


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    informe = main()
    for k, v in informe.items():
        print(f"{k} ({len(v)}): {v}")

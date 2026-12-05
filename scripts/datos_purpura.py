"""Genera data/purpura.json: si cada Pokémon de Champions se puede conseguir en
Pokémon Púrpura SIN DLC, y cómo. Fuente: Pokédex de Escarlata/Púrpura de Serebii.

Niveles:
  facil       -> se consigue de forma permanente en Púrpura (salvaje, incursión 1-6★, evolución...)
  intercambio -> solo intercambiando (exclusivo de Escarlata, evolución por intercambio)
  no          -> no se puede en Púrpura sin DLC (solo HOME, solo DLC, solo evento...)
Las páginas de Serebii se guardan en caché 30 días: esto casi nunca cambia.
"""
import json
import re
import sys
from datetime import datetime

from comun import DATA, descargar, guardar_json, leer_json, texto_plano, to_id

HORAS = 24 * 30
CABECERAS_DLC = ("The Teal Mask", "The Indigo Disk", "The Hidden Treasure of Area Zero",
                 "Legends: Z-A", "Legends: Z-A Mega Dimension", "Flavor Text")

# Formas cuyo caso no se deduce de la página de la especie (Serebii mezcla todas las formas).
FORMAS_MANUAL = {
    "taurospaldeacombat": ("facil", "Salvaje en Paldea (Tauros de Paldea, raza combatiente)"),
    "taurospaldeaaqua": ("facil", "Salvaje en Paldea (raza acuática: exclusiva de Púrpura)"),
    "taurospaldeablaze": ("intercambio", "Raza ardiente: exclusiva de Escarlata"),
    # Serebii detalla las formas de Lycanroc dentro de la misma línea
    "lycanrocdusk": ("facil", "Salvaje en la Provincia Norte (Zona 1)"),
    "lycanrocmidnight": ("facil", "Salvaje: Cueva Alfornada, Área Cero, Pasaje Dalizapa, Montaña Glaseado, Provincia Norte (Zona 1)"),
    "sinistchamasterpiece": ("no", "Requiere el DLC (El tesoro oculto del Área Cero)"),
    # Comprobado en la Pokédex SV de Serebii (notas de forma)
    **{f"rotom{f}": ("facil", "Captura Rotom (Provincia Este/Oeste, Zona 2) y cambia su forma con el Catálogo Rotom")
       for f in ("heat", "wash", "frost", "fan", "mow")},
    "toxtricitylowkey": ("facil", "Toxtricity salvaje en la Cueva Alfornada; al evolucionar, la forma depende de la naturaleza"),
    "polteageistantique": ("facil", "Evoluciona de un Sinistea genuino (raro en estado salvaje) con la Tetera Rota"),
    "floetteeternal": ("no", "Floette de flor eterna: solo de evento"),
}
# Formas que salen con la especie en Púrpura (comprobado): no hace falta marcarlas "sin verificar"
FORMAS_CON_LA_ESPECIE = {"mausholdfour", "squawkabillyblue", "squawkabillyyellow", "squawkabillywhite",
                         "tatsugiridroopy", "tatsugiristretchy"}
REGIONALES_SIN_DLC = ("Alola", "Galar", "Hisui")
NIVEL_ORDEN = {"facil": 0, "intercambio": 1, "no": 2}


LUGARES = [
    (r"\bNorth Province\b", "Provincia Norte"), (r"\bSouth Province\b", "Provincia Sur"),
    (r"\bEast Province\b", "Provincia Este"), (r"\bWest Province\b", "Provincia Oeste"),
    (r"\bArea (One|Two|Three|Four|Five|Six)\b", lambda m: "Zona " + str(
        ["One", "Two", "Three", "Four", "Five", "Six"].index(m.group(1)) + 1)),
    (r"^Fixed:\s*", "Fijos: "), (r"\bCasseroya Lake\b", "Lago Casseroya"),
    (r"\bArea Zero\b", "Área Cero"), (r"\bGreat Crater of Paldea\b", "Gran Cráter de Paldea"),
    (r"\bAsado Desert\b", "Desierto Asado"), (r"\bTagtree Thicket\b", "Arboleda Tagtree"),
    (r"\bGlaseado Mountain\b", "Montaña Glaseado"), (r"\bDalizapa Passage\b", "Pasaje Dalizapa"),
    (r"\bSocarrat Trail\b", "Senda Socarrat"), (r"\bAlfornada Cavern\b", "Cueva Alfornada"),
    (r"\bPoco Path\b", "Camino Poco"), (r"\bInlet Grotto\b", "Gruta de la Ensenada"),
    (r"\bGift\b", "Regalo"), (r"\bEvolve\b", "Evoluciona de"), (r"^Titan:\s*", "Pokémon Dominante: "),
    (r"\bPokemon League\b", "Liga Pokémon"), (r"\bAll over Paldea\b", "por todo Paldea"),
    (r"\b(North|South|East|West) Paldean Sea\b", lambda m: "Mar " + {"North": "Norte", "South": "Sur",
                                                                     "East": "Este", "West": "Oeste"}[m.group(1)] + " de Paldea"),
]


def traducir_lugar(texto):
    for patron, rep in LUGARES:
        texto = re.sub(patron, rep, texto)
    return texto.replace(" , ", ", ")


FIN_DE_SECCION = ("Flavor Text", "Attacks", "Pokémon Legends", "Pokémon Scarlet", "Level Up",
                  "Stats", "Usage", "Evolutionary Chain")


def bloque_purpura(slug):
    """Líneas de 'Locations' de Púrpura en el juego base, o None si no hay página."""
    html = descargar(f"https://www.serebii.net/pokedex-sv/{slug}/", HORAS, nombre_cache=f"sv_{slug}.html")
    if html is None:
        return None
    lineas = texto_plano(html)
    try:
        i = lineas.index("Locations")
    except ValueError:
        return []
    base = []
    for l in lineas[i + 1:]:
        # Fin del bloque del juego base: una cabecera de DLC o la siguiente sección de la página
        # (en algunas páginas, como las de los Regis, tras "Locations" viene directamente "Attacks").
        if l in CABECERAS_DLC or l.startswith(FIN_DE_SECCION):
            break
        base.append(l)
    if "Violet" not in base:
        return []
    return [l for l in base[base.index("Violet") + 1:] if l not in ("Scarlet", "- In-Depth Details")]


class Disponibilidad:
    def __init__(self, dex):
        self.dex = dex
        self.memo = {}
        self.revisar = []

    def especie(self, slug, pid, profundidad=0):
        """Devuelve (nivel, como, lineas) para una especie (forma base)."""
        if slug in self.memo:
            return self.memo[slug]
        lineas = bloque_purpura(slug)
        if lineas is None:
            res = ("no", "No está en Escarlata/Púrpura", [])
        elif not lineas or all("Transfer from Pok" in l for l in lineas):
            evento = any("event" in l.lower() for l in lineas)
            res = ("no", "No se puede capturar en Púrpura sin DLC (solo por HOME" +
                   (" o en eventos)" if evento else ")"), lineas)
        else:
            res = self._clasificar(lineas, pid, profundidad)
        self.memo[slug] = res
        return res

    def _clasificar(self, lineas, pid, profundidad):
        texto = " | ".join(lineas)
        if any("Trade from Scarlet" in l for l in lineas):
            return ("intercambio", "Exclusivo de Escarlata (hay que intercambiarlo)", lineas)
        if any("Starter Pok" in l for l in lineas):
            return ("intercambio", "Inicial de Paldea: solo uno por partida (los otros, por intercambio)", lineas)
        modos = []
        nivel = "no"
        saltar_biomas = False
        for l in lineas:
            if l.endswith("Wild Spawn Biomes"):
                saltar_biomas = True  # la línea siguiente es la lista de biomas: no aporta
                continue
            if saltar_biomas:
                saltar_biomas = False
                continue
            m = re.match(r"Evolve (.+)", l)
            if m:
                pre = m.group(1).strip()
                pre_slug = pre.lower().replace(" ", "")
                if profundidad < 4:
                    n2, c2, _ = self.especie(pre_slug, to_id(pre), profundidad + 1)
                else:
                    n2, c2 = "no", "?"
                if self.dex.get(pid, {}).get("evoType") == "trade":
                    n2 = "intercambio" if n2 == "facil" else n2
                    modos.append(f"Evoluciona de {pre} por intercambio")
                else:
                    if "inicial de paldea" in c2.lower():
                        corto = "inicial de Paldea: solo uno por partida, los otros por intercambio"
                    else:
                        corto = c2 if len(c2) <= 90 else c2[:88].rsplit(",", 1)[0] + "…"
                    modos.append(f"Evoluciona de {pre} ({corto})")
                nivel = min(nivel, n2, key=NIVEL_ORDEN.get)
                continue
            if l.startswith("Tera Raid"):
                estrellas = sorted({int(s) for s in re.findall(r"(\d) Star", l)})
                fijas = [s for s in estrellas if s <= 6]
                if fijas:
                    modos.append("Incursiones Teracristal " + "/".join(f"{s}★" for s in fijas))
                    nivel = "facil"
                elif estrellas:
                    modos.append("Solo incursiones de evento " + "/".join(f"{s}★" for s in estrellas))
                continue
            if "Transfer from Pok" in l or l.startswith("Trade ") or l in ("Map", "Details"):
                continue
            # Cualquier otra línea es un lugar o encuentro fijo dentro del juego
            modos.append(traducir_lugar(l))
            nivel = "facil"
        tags = self.dex.get(pid, {}).get("tags", [])
        if nivel == "facil" and any("Legendary" in t or "Mythical" in t for t in tags) \
                and not any(m.startswith("Incursiones") for m in modos):
            return ("facil", "Legendario: solo una vez por partida — " + "; ".join(modos), lineas)
        return (nivel, "; ".join(modos) or texto, lineas)

    def pokemon(self, p):
        pid, e = p["id"], self.dex[p["id"]]
        forma = e.get("forme", "")
        if pid in FORMAS_MANUAL:
            nivel, como = FORMAS_MANUAL[pid]
            return {"nivel": nivel, "como": como, "fuente": "regla manual"}
        if forma and forma.split("-")[0] in REGIONALES_SIN_DLC:
            return {"nivel": "no", "como": f"La forma de {forma} no se puede conseguir en Púrpura sin DLC",
                    "fuente": "regla: formas de Alola/Galar/Hisui"}
        nivel, como, lineas = self.especie(p["slug"], to_id(e.get("baseSpecies", e["name"])))
        res = {"nivel": nivel, "como": como, "fuente": "Serebii", "serebii": lineas}
        if forma and forma != "F" and nivel != "no" and pid not in FORMAS_CON_LA_ESPECIE:
            res["revisar"] = True
            self.revisar.append(f"{p['en']}: dato de la especie, no de la forma ({nivel}: {como})")
        return res


def main():
    champions = leer_json("champions.json")
    if not champions:
        sys.exit("Primero ejecuta datos_champions.py")
    dex = json.loads(descargar("https://play.pokemonshowdown.com/data/pokedex.json", 24 * 7))
    disp = Disponibilidad(dex)
    salida = {}
    total = len(champions["pokemon"])
    for i, p in enumerate(champions["pokemon"], 1):
        if not p.get("slug"):
            disp.revisar.append(f"{p['en']}: sin página de Serebii")
            continue
        salida[p["id"]] = disp.pokemon(p)
        print(f"  [{i}/{total}] {p['en']}: {salida[p['id']]['nivel']}", flush=True)
    guardar_json("purpura.json", {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "juego": "Pokémon Púrpura (sin DLC)",
        "fuente": "Serebii.net (pokedex-sv) + reglas manuales para formas",
        "pokemon": salida,
    })
    from collections import Counter
    print(Counter(v["nivel"] for v in salida.values()))
    nombres = {p["id"]: p["es"] for p in champions["pokemon"]}
    lineas = ["# Informe de revisión: disponibilidad en Púrpura (sin DLC)", "",
              f"Generado el {datetime.now():%d/%m/%Y}. Casos que conviene comprobar a mano:", ""]
    lineas += [f"- {r}" for r in disp.revisar] or ["- Ninguno."]
    lineas += ["", "## Solo con intercambio", ""]
    lineas += [f"- {nombres[k]}: {v['como']}" for k, v in salida.items() if v["nivel"] == "intercambio"]
    lineas += ["", "## Reglas manuales aplicadas", ""]
    lineas += [f"- {nombres.get(k, k)}: {v['como']}" for k, v in salida.items() if v.get("fuente") != "Serebii"]
    (DATA / "informe_purpura.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("  -> data/informe_purpura.md")
    return disp.revisar


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for r in main():
        print("REVISAR:", r)

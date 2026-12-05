"""Genera data/uso.json: % de uso de cada Pokémon en la regulación vigente.

Fuentes:
  1. Limitless (API pública): calculamos nosotros el % con los equipos completos de los torneos
     de la regulación vigente. Sabemos exactamente cuántos equipos hay detrás de cada número.
  2. Pikalytics: su resumen de la regulación (torneos) y, si ya existe, el de ranked.
Los torneos ya procesados se guardan en data/limitless_torneos.json para no volver a pedirlos.
"""
import json
import re
import sys
from datetime import date, datetime

from comun import descargar, guardar_json, leer_json, to_id

LIMITLESS = "https://play.limitlesstcg.com/api"
PIKA = "https://www.pikalytics.com"
MIN_JUGADORES = 8


class Mapeo:
    """Nombres de Limitless / Pikalytics -> id de caja de champions.json"""

    def __init__(self, champions, dex):
        self.ids = {p["id"] for p in champions["pokemon"]}
        self.dex = dex
        self.desconocidos = set()

    def __call__(self, nombre):
        pid = to_id(nombre.replace("♀", "-F").replace("♂", ""))
        for _ in range(3):
            if pid in self.ids:
                return pid
            e = self.dex.get(pid)
            if not e:
                break
            forma = e.get("forme", "")
            if "Mega" in forma:  # Charizard-Mega-Y -> Charizard ; Tatsugiri-Droopy-Mega -> Tatsugiri-Droopy
                pid = to_id(e.get("battleOnly") or e["baseSpecies"])
            elif e.get("baseSpecies"):
                pid = to_id(e["baseSpecies"])  # forma estética -> especie
            else:
                break
        if pid in self.ids:
            return pid
        self.desconocidos.add(nombre)
        return None


def es_de_regulacion(torneo, reg):
    """¿El torneo es de la regulación `reg` (p. ej. 'M-D')? Limitless no siempre pone bien el formato."""
    letra = reg.split("-")[-1]
    if torneo.get("format") == reg:
        return True
    nombre = torneo.get("name", "")
    propio = re.search(rf"(?i)\bM-?{letra}\b|reg(ulation)?\.?\s*M?-?{letra}\b", nombre)
    otro = re.search(r"(?i)\bM-?[A-Z]\b", re.sub(rf"(?i)\bM-?{letra}\b", "", nombre))
    return bool(propio) and not otro


def uso_limitless(reg, inicio, mapeo):
    guardados = leer_json("limitless_torneos.json", {}) or {}
    nuevos = 0
    pagina = 1
    while True:
        lista = json.loads(descargar(f"{LIMITLESS}/tournaments?game=VGC&limit=50&page={pagina}"))
        if not lista:
            break
        for t in lista:
            if t["date"][:10] < inicio:
                continue
            if t["id"] in guardados or (t.get("players") or 0) < MIN_JUGADORES or not es_de_regulacion(t, reg):
                continue
            # Solo torneos ya terminados (los de hoy pueden estar en curso)
            if t["date"][:10] >= date.today().isoformat():
                continue
            standings = json.loads(descargar(f"{LIMITLESS}/tournaments/{t['id']}/standings") or "[]")
            equipos = [s["decklist"] for s in standings if s.get("decklist")]
            cuenta = {}
            for eq in equipos:
                for pid in {mapeo(p.get("id") or p.get("name", "")) for p in eq} - {None}:
                    cuenta[pid] = cuenta.get(pid, 0) + 1
            guardados[t["id"]] = {"nombre": t["name"], "fecha": t["date"][:10], "jugadores": t["players"],
                                  "equipos": len(equipos), "cuenta": cuenta}
            nuevos += 1
            print(f"  + {t['date'][:10]} {t['name']} ({len(equipos)} equipos)", flush=True)
        if lista[-1]["date"][:10] < inicio:
            break
        pagina += 1
    guardar_json("limitless_torneos.json", guardados)
    validos = [t for t in guardados.values() if t["fecha"] >= inicio]
    total = sum(t["equipos"] for t in validos)
    uso = {}
    for t in validos:
        for pid, n in t["cuenta"].items():
            uso[pid] = uso.get(pid, 0) + n
    print(f"  Limitless: {nuevos} torneos nuevos, {len(validos)} en total, {total} equipos")
    return {
        "nombre": "Limitless (torneos)", "tipo": "torneos", "regulacion": reg,
        "desde": inicio, "hasta": max((t["fecha"] for t in validos), default=None),
        "torneos": len(validos), "equipos": total,
        "uso": {k: round(100 * v / total, 2) for k, v in sorted(uso.items(), key=lambda x: -x[1])} if total else {},
        "nota": "Calculado por la app con los equipos completos publicados en Limitless.",
    }


def tabla_pikalytics(codigo, mapeo):
    md = descargar(f"{PIKA}/ai/pokedex/{codigo}")
    if not md:
        return None
    fecha = re.search(r"Data Updated\*\*:\s*([\d-]+)", md)
    uso = {}
    for nombre, pct in re.findall(r"^\|\s*\d+\s*\|\s*\*\*(.+?)\*\*\s*\|\s*([\d.]+)%", md, flags=re.M):
        pid = mapeo(nombre)
        if pid:
            uso[pid] = round(uso.get(pid, 0) + float(pct), 2)
    return {"codigo": codigo, "fecha": fecha.group(1) if fecha else None, "uso": uso,
            "nota": "Pikalytics solo publica los 50 más usados; el resto se muestra como «fuera del top 50»."}


def uso_pikalytics(reg, mapeo):
    letras = reg.lower().replace("-", "")  # 'md'
    sitemap = descargar(f"{PIKA}/ai-sitemap.md") or ""
    codigos = sorted(set(re.findall(r"/ai/pokedex/([a-z0-9]+)", sitemap)))
    torneos = next((c for c in codigos if c == f"championstournamentsreg{letras}"), None) \
        or next((c for c in codigos if c.startswith("gen9champions") and c.endswith(f"reg{letras}")), None)
    ranked = sorted(c for c in codigos if c.startswith(f"battledatareg{letras}"))
    res = []
    if torneos:
        t = tabla_pikalytics(torneos, mapeo)
        if t:
            t.update({"nombre": "Pikalytics (torneos)", "tipo": "torneos"})
            res.append(t)
    if ranked:
        r = tabla_pikalytics(ranked[-1], mapeo)  # la temporada más reciente
        if r:
            r.update({"nombre": "Pikalytics (ranked oficial)", "tipo": "ranked"})
            res.append(r)
    print(f"  Pikalytics: torneos={torneos} ranked={ranked[-1] if ranked else 'sin datos aún'}")
    return res


def main():
    champions = leer_json("champions.json")
    if not champions:
        sys.exit("Primero ejecuta datos_champions.py")
    dex = json.loads(descargar("https://play.pokemonshowdown.com/data/pokedex.json", 24 * 7))
    mapeo = Mapeo(champions, dex)
    reg = champions["regulacion"]
    print(f"Uso en {reg['nombre']} desde {reg['inicio']}...")
    fuentes = [uso_limitless(reg["nombre"], reg["inicio"], mapeo)] + uso_pikalytics(reg["nombre"], mapeo)
    guardar_json("uso.json", {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "regulacion": reg["nombre"],
        "fuentes": fuentes,
    })
    if mapeo.desconocidos:
        print("Nombres sin reconocer:", sorted(mapeo.desconocidos))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

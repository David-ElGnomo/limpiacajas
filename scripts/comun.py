"""Utilidades comunes: descargas educadas con caché y escritura de JSON."""
import json
import os
import re
import time
import html as htmlmod
import urllib.request
import urllib.error
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
CACHE = Path(__file__).resolve().parent / "cache"
UA = "Limpiacajas/0.1 (proyecto personal sin animo de lucro)"

# Pausa mínima entre peticiones al mismo dominio (segundos), para no machacar a nadie.
PAUSA = {
    "www.serebii.net": 3.0,
    "play.limitlesstcg.com": 6.5,  # su API permite 50 peticiones cada 5 minutos
    "www.pikalytics.com": 3.0,
}
_ultima = {}


def descargar(url, cache_horas=None, nombre_cache=None):
    """Devuelve el texto de `url`. Si `cache_horas` se indica, reutiliza la copia local
    mientras no sea más antigua que eso (None = no usar caché; float('inf') = para siempre).
    Devuelve None si la página no existe (404)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    nombre = nombre_cache or re.sub(r"[^A-Za-z0-9._-]+", "_", url)[-150:]
    ruta = CACHE / nombre
    if cache_horas is not None and ruta.exists():
        edad_h = (time.time() - ruta.stat().st_mtime) / 3600
        if edad_h < cache_horas:
            texto = ruta.read_text(encoding="utf-8")
            return None if texto == "__404__" else texto

    host = urlparse(url).netloc
    espera = PAUSA.get(host, 1.0) - (time.time() - _ultima.get(host, 0))
    if espera > 0:
        time.sleep(espera)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
            break
        except urllib.error.HTTPError as e:
            _ultima[host] = time.time()
            if e.code == 404:
                ruta.write_text("__404__", encoding="utf-8")
                return None
            if e.code == 429 or e.code >= 500:
                time.sleep(30 * (intento + 1))
                continue
            raise
        except urllib.error.URLError:
            time.sleep(10 * (intento + 1))
    else:
        raise RuntimeError(f"No se pudo descargar {url}")
    _ultima[host] = time.time()
    texto = datos.decode("utf-8", errors="replace")
    ruta.write_text(texto, encoding="utf-8")
    return texto


def texto_plano(html):
    """Quita etiquetas HTML y devuelve líneas de texto no vacías."""
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", html)
    t = re.sub(r"<br\s*/?>|</tr>|</p>|</h\d>|</div>|</td>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = htmlmod.unescape(t)
    lineas = (re.sub(r"\s+", " ", l).strip() for l in t.split("\n"))
    return [l for l in lineas if l]


def guardar_json(nombre, obj):
    """Escribe data/<nombre>. Si solo cambiaría la fecha 'generado', no toca el archivo
    (así la actualización diaria no crea cambios vacíos)."""
    DATA.mkdir(exist_ok=True)
    ruta = DATA / nombre
    if ruta.exists() and isinstance(obj, dict):
        try:
            viejo = json.loads(ruta.read_text(encoding="utf-8"))
            if {k: v for k, v in viejo.items() if k != "generado"} == \
                    json.loads(json.dumps({k: v for k, v in obj.items() if k != "generado"})):
                print(f"  = {ruta.relative_to(RAIZ)} (sin cambios)")
                return
        except (ValueError, OSError):
            pass
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  -> {ruta.relative_to(RAIZ)}")


def leer_json(nombre, defecto=None):
    ruta = DATA / nombre
    if not ruta.exists():
        return defecto
    return json.loads(ruta.read_text(encoding="utf-8"))


def to_id(s):
    """Igual que toID de Showdown: minúsculas y solo letras/números."""
    return re.sub(r"[^a-z0-9]", "", s.lower())

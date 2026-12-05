"""Actualiza los datos de la app.

  python scripts/actualizar.py          -> regulación, Roster Ranch y uso
  python scripts/actualizar.py --auto   -> uso siempre; Serebii solo si toca (lo usa la tarea diaria)
  python scripts/actualizar.py --todo   -> además, la disponibilidad en Púrpura (lento la primera vez)

En modo --auto, Serebii se consulta solo si los datos tienen más de 7 días o si la
regulación guardada ya ha terminado, para no pedirle páginas cada día.
"""
import sys
from datetime import date, datetime

import datos_champions
import datos_purpura
import datos_uso
from comun import leer_json


def toca_serebii():
    c = leer_json("champions.json")
    if not c:
        return True
    fin = c["regulacion"].get("fin")
    if fin and date.today().isoformat() >= fin:
        print("La regulación guardada ha terminado: buscando la nueva.")
        return True
    edad = (datetime.now() - datetime.fromisoformat(c["generado"])).days
    return edad >= 7


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    auto = "--auto" in sys.argv
    if not auto or toca_serebii():
        print("== Champions (Serebii)")
        datos_champions.main()
    else:
        print("== Champions: datos recientes, no hace falta pedir nada a Serebii")
    if "--todo" in sys.argv:
        print("== Púrpura (Serebii)")
        datos_purpura.main()
    print("== Uso (Limitless + Pikalytics)")
    datos_uso.main()
    print("Listo.")

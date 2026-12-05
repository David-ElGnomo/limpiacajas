# Limpiacajas · Pokémon Champions

Web para decidir qué Pokémon de la caja de **Pokémon Champions** puedes soltar, pensada para la
**regulación vigente** (ahora M-D) y para quien tiene **Pokémon Púrpura sin DLC** y HOME gratis.

Para cada Pokémon te dice:
- si es **visitante de HOME** → «Devuélvelo a HOME» (no se pierde);
- si lo puedes **volver a conseguir**: reclutándolo en el Roster Ranch o en Púrpura (y cómo);
- cuánto **se usa** en la regulación vigente (torneos y, cuando haya, ranked), con fecha y tamaño de muestra;
- y un veredicto con el porqué: **Puedes soltarlo / Piénsatelo / Guárdalo**.

La caja se guarda solo en tu navegador. En la pestaña «Datos» puedes descargar una copia.

## Datos

| Archivo | Qué es | Fuente | Se actualiza |
|---|---|---|---|
| `data/champions.json` | Regulación vigente, legales, Roster Ranch, regalos | Serebii | cuando cambia la regulación |
| `data/purpura.json` | Cómo se consigue cada Pokémon en Púrpura sin DLC | Serebii (Pokédex SV) | casi nunca |
| `data/uso.json` | % de uso en la regulación vigente | Limitless (calculado) + Pikalytics | a diario |
| `data/limitless_torneos.json` | Torneos ya procesados (para no volver a pedirlos) | Limitless | a diario |

Para actualizar a mano (necesita Python 3.10+, sin instalar nada más):

```
python scripts/actualizar.py          # regulación, Roster Ranch y uso
python scripts/actualizar.py --todo   # además, Púrpura (lento la primera vez)
```

Para verla en el PC: `python -m http.server 8642` y abrir http://localhost:8642

## Limitaciones conocidas
- Serebii solo lista los Pokémon que *se añaden* en cada regulación; se asume que son acumulativas.
- Algunas formas (Rotom, Lycanroc, Squawkabilly…) no aparecen aparte en las listas de legales: se dan por
  legales si la forma base lo es, y su disponibilidad en Púrpura es la de la especie (marcado «sin verificar»).
- Pikalytics solo publica el top 50 de uso; Limitless da el % de todos, con el nº de equipos detrás.
- Los datos de ranked de una regulación solo se publican al acabar cada temporada.

Datos de terceros: Serebii.net, Pikalytics, Limitless, Pokémon Showdown y PokéAPI. Pokémon es © Nintendo / Game Freak / The Pokémon Company.

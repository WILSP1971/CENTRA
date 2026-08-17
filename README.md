# CENTRA

Predictor estadístico de combinaciones para **MiLoto** (Baloto Colombia).

Toma el histórico publicado en [https://www.baloto.com/miloto/resultados/](https://www.baloto.com/miloto/resultados/) y propone **5 grupos de 5 números** (del 1 al 39) usando un ensamble de señales: frecuencia, recencia, atraso, parejas y forma típica de un sorteo.

> MiLoto es un juego de azar. Ningún algoritmo puede garantizar un premio. Este proyecto organiza el histórico en combinaciones diversas; no es un consejo de apuesta.

## Cómo jugar MiLoto

- Se eligen **5 números del 1 al 39**.
- Hay sorteo lunes, martes, jueves y viernes (10:00 p.m. a 10:15 p.m.).
- El archivo analizado cubre los sorteos **#1 (20 oct 2023)** a **#589 (14 ago 2026)**.

## Uso

```bash
python3 -m miloto fetch      # actualiza data/miloto_results.json desde baloto.com
python3 -m miloto analyze    # frecuencias, atrasos y último sorteo
python3 -m miloto predict    # imprime los 5 grupos candidatos
python3 -m miloto backtest   # walk-forward vs azar
```

`predict` acepta `--seed` (reproducible) y `--json`.

## Cómo funciona el ensamble

Cada número recibe un puntaje 0–1 en seis señales calculadas sobre el histórico:

| Señal | Qué mide |
| --- | --- |
| Frecuencia | Cuántas veces ha salido en todo el archivo |
| EMA | Media móvil exponencial (números “calientes”) |
| Reciente | Apariciones en los últimos 40 sorteos |
| Atraso | Sorteos sin salir / intervalo medio histórico |
| Parejas | Co-ocurrencia con el último resultado |
| Transición | Qué tan a menudo aparece en el sorteo siguiente |

Los **5 grupos** no usan la misma receta:

1. **Calientes históricos** — frecuencia + EMA.
2. **Atrasados / due** — números que “deberían” haber salido ya, según su ritmo.
3. **Ensamble equilibrado** — mezcla de todas las señales y forma típica.
4. **Tendencia reciente** — últimos 40 sorteos y transición desde el último.
5. **Afinidad de parejas** — números que históricamente salen juntos.

Al armar cada tiquete se favorece una forma parecida a la del archivo (suma cerca de 100, 2–3 impares, 2–3 bajos, poca consecutividad, cobertura de décadas) y se penaliza copiar el último sorteo o repetir exactamente un resultado pasado. Los grupos se diversifican para no devolver cinco veces los mismos números.

Un backtest walk-forward (369 sorteos, 5 tiquetes por fecha) queda en el mismo rango que cinco combinaciones al azar (~1.47 vs ~1.49 aciertos máximos por sorteo). Eso es lo esperable si el juego es justo: el valor del ensamble está en diversificar y respetar la forma típica, no en una ventaja medible.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```

Sin dependencias externas: solo biblioteca estándar de Python 3.

# CENTRA

Predictor estadístico de combinaciones para **MiLoto** (Baloto Colombia), con un **dashboard HTML** que se actualiza solo al ejecutarlo desde VS Code.

Toma el histórico publicado en [https://www.baloto.com/miloto/resultados/](https://www.baloto.com/miloto/resultados/) y propone **5 grupos de 5 números** (del 1 al 39).

> MiLoto es un juego de azar. Ningún algoritmo puede garantizar un premio. Este proyecto organiza el histórico en combinaciones diversas; no es un consejo de apuesta.

## Ejecutar desde VS Code

1. Abre esta carpeta como workspace.
2. Instala la extensión **Python** si VS Code te la pide.
3. Abre `app.py` y pulsa **F5**, o el botón ▶️ Run.

Eso hace, en este orden:

1. Consulta [los resultados oficiales](https://www.baloto.com/miloto/resultados/) e incorpora el último sorteo.
2. Recalcula los 5 grupos.
3. Genera `web/dashboard.html`.
4. Abre el navegador en `http://127.0.0.1:8765/`.

En el HTML, el botón **Actualizar desde baloto.com** vuelve a consultar la página y refresca los grupos.

También puedes usar **Terminal → Run Task → MiLoto: actualizar y abrir dashboard**.

```bash
python3 app.py
python3 -m miloto dashboard
python3 -m miloto dashboard --no-serve --no-browser   # solo genera el HTML
```

## Cómo jugar MiLoto

- Se eligen **5 números del 1 al 39**.
- Hay sorteo lunes, martes, jueves y viernes (10:00 p.m. a 10:15 p.m.).

## Otros comandos

```bash
python3 -m miloto fetch      # descarga todo el histórico
python3 -m miloto analyze    # frecuencias, atrasos y último sorteo
python3 -m miloto predict    # imprime los 5 grupos en consola
python3 -m miloto backtest   # walk-forward vs azar
```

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

# CENTRA

Predictor estadístico de **Baloto** y **Revancha** a partir del histórico oficial
[https://www.baloto.com/resultados](https://www.baloto.com/resultados).

## Qué hace

Cada vez que se ejecuta:

1. Consulta la página de resultados y toma el **último sorteo**.
2. Actualiza el histórico local (la primera vez descarga todas las páginas).
3. Aplica **el mismo algoritmo** a Baloto y a Revancha (cada urna por separado).
4. Calcula **5 grupos** de 5 balotas (1–43) + Superbalota (1–16) para cada sorteo.
5. Genera `output/predicciones.html` y lo abre en el navegador.

Baloto es un juego de azar. El programa no garantiza premios: combina frecuencia,
recencia, números atrasados, equilibrio de la jugada y co-ocurrencia de parejas.

## Cómo ejecutarlo en VS Code

1. Abra esta carpeta como workspace.
2. Use Python 3.10 o superior (sin paquetes extra).
3. Pulse **F5** y elija **Predecir Baloto y Revancha**, o ejecute en la terminal:

```bash
python main.py
```

Para generar el HTML sin abrir el navegador:

```bash
python main.py --no-open
```

También puede correr la tarea *Actualizar predicción Baloto* (Terminal → Run Task).

## Grupos (idénticos en ambos sorteos)

| Grupo | Enfoque |
| --- | --- |
| Calientes | Números más frecuentes en el histórico de esa urna |
| En racha | Más peso a sorteos recientes |
| Atrasados | Números que llevan más de lo normal sin salir |
| Equilibrio | Perfil típico (suma, par/impar, altos/bajos) |
| Consenso inteligente | Ensamble de las señales anteriores + parejas |

Juegue con responsabilidad. Prohibida la venta a menores de edad.

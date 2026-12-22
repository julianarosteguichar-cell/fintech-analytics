# Fintech Analytics

¿Cómo se investiga una caída en la aprobación de pagos? ¿Cuánto dinero queda por conciliar si algunos abonos se duplican y otros faltan?

Demo interactiva con **100.000 intentos sintéticos** en pesos argentinos. Python, Pandas y NumPy generan las operaciones. SQLite procesa la conciliación y Streamlit con Plotly permite investigar cada caso. Funciona sin cuentas externas, credenciales ni archivos privados.

![Aprobación diaria de crédito y falla de red simulada](docs/fintech-analytics.png)

## Recorrido de dos minutos

1. En **Resumen**, elegí Crédito. La aprobación global de ese medio es del 89,27 %. El 6 de septiembre cae al 53,72 %. Acotá las fechas a ese día, revisá los motivos de rechazo y compará con Débito. La falla de red se introdujo deliberadamente en crédito.
2. Volvé al período completo y elegí Todos en ambos selectores. En **Conciliación**, seleccioná Duplicado y desplegá los abonos de un ID. Investigaría primero los casos de mayor desvío absoluto y verificaría los comprobantes antes de ajustar saldos.
3. En **Riesgo**, cambiá el umbral para medir el tamaño de la cola de revisión. La regla combina importe con dispositivo nuevo u horario de madrugada. Es una señal heurística y no determina si hubo fraude.
4. En **Margen**, compará comisiones menos costos variables. El cálculo excluye impuestos, costos fijos y ajustes de liquidación.
5. En **Método**, inspeccioná la consulta y descargá los dos conjuntos filtrados como CSV con separador de punto y coma y coma decimal.

## Resultados reproducibles

| Control | Resultado |
|---|---:|
| Aprobados | 92.544 |
| Rechazados | 7.456 |
| Conciliados | 90.747 |
| Sin abono | 751 |
| Con abono duplicado | 383 |
| Con importe distinto | 663 |

Los 1.797 casos suman **ARS 43.029.202,17** en diferencias absolutas. El saldo neto de **−ARS 15.388.583,71** oculta parte del trabajo pendiente porque compensa excesos y faltantes. Estos importes son ficticios y no representan pérdidas verificadas.

## Ejecución

Desde la carpeta del proyecto, con Python 3.12 o 3.13 y un entorno virtual activo si se desea aislar las dependencias.

~~~sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
~~~

En Windows con las dependencias instaladas también se puede abrir `Abrir demo.cmd`. Para desplegar en Streamlit Community Cloud, usar el repositorio con esta carpeta como raíz, rama `main`, archivo `app.py` y Python 3.12. No requiere secretos.

## Diseño y límites

- [Generador y controles](engine.py) · Semilla 42, 90 días desde el 01/07/2026, cinco rubros y cuatro medios. Un ID por intento. Los pagos rechazados no generan comisiones ni abonos. Las tasas son ilustrativas.
- [SQL de conciliación](sql/reconcile.sql) · Importes enteros en centavos. Se agrupan los abonos por ID antes del LEFT JOIN para conservar una fila por pago aprobado. El importe esperado es el bruto menos la comisión. La diferencia es lo recibido menos lo esperado.
- Cada pago aprobado debería tener un único abono y se considera vencido. No se modelan pagos parciales, plazos bancarios, contracargos ni devoluciones. El motor rechaza IDs de pago repetidos y abonos sin un pago aprobado.
- [Interfaz](app.py) · Los filtros se aplican por fecha de origen del pago, inclusive. Los archivos descargados expresan montos en pesos. La base se construye en memoria.
- [Pruebas](test_app.py) · Cubren totales, claves, umbrales y navegación con Streamlit AppTest. GitHub Actions ejecuta el conjunto en cada push y pull request.

~~~sh
python -m pip install pytest==8.4.2
python -m pytest -q
~~~

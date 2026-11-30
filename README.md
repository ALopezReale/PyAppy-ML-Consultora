# PyAppy-ML-Consultora
Fidelización de clientes con potencial a convertirse en clientes de alto valor mediante un sistema de recomendación

**Datos:** [Pakistan's Largest E-Commerce Dataset (Kaggle)](https://www.kaggle.com/datasets/zusmani/pakistans-largest-ecommerce-dataset), de julio 2016 a agosto 2018.
**Para instalar y ejecutar el proyecto:** ver la [guía de ejecución](docs/guia_ejecucion.md).

## ETL: hallazgos principales

| | |
|---|---|
| Filas del CSV | 1.048.575 |
| Transacciones reales | 584.524 (el 44 % del CSV era relleno vacío del export a Excel) |
| **Dataset limpio** | **582.701 filas** (se elimina solo el 0,31 % de las reales) |
| Compras válidas | 314.565 (54,0 %) |
| Clientes / productos con compra válida | 79.946 / 63.970 |

1. **Casi la mitad del archivo estaba vacía.** 464.051 filas y 5 columnas sin ningún dato.
2. **Había productos de prueba mezclados con las ventas.** 25 SKUs internos (`test-product`, `test bundle`…) con 1.773 filas. Se eliminan para que el recomendador no los sugiera. 53 clientes con ≥ 30 % de compras de prueba se marcan como `cuenta_interna_probable`.
3. **Solo el 54 % de las transacciones son compras concretadas.** Una compra válida es un estado concretado (complete, received, closed, paid, cod, exchange) con precio mayor a 0. Las demás (canceladas, reembolsos, pendientes) se conservan con la bandera `es_compra_valida`, porque también describen comportamiento.
4. **`grand_total` es el total del pedido, no de la línea.** Sumarlo por producto infla el ticket. El ticket promedio se calcula por pedido, y el volumen de compra por línea con `monto_bruto` (price × qty).
5. **Los descuentos no son confiables a nivel línea.** En 9.711 filas el descuento supera el precio de esa línea: se marcan y `monto_linea` se recorta a 0.
6. **Los problemas se marcan en lugar de borrarse.** Precio cero, total negativo, cantidades mayores a 100 y descuentos inconsistentes quedan como banderas, y el EDA decide qué hacer con ellos.
7. **Para el modelado:** el 64,6 % de los clientes compró una sola vez (*cold start*) y la matriz cliente × producto está vacía en un 99,995 % (*sparsity*). Hay picos en noviembre (11.11 y Black Friday) que afectan el split temporal.

**Detalle:** cada decisión con su criterio e impacto en [`docs/decisiones_etl.md`](docs/decisiones_etl.md), las columnas en [`docs/diccionario_datos.md`](docs/diccionario_datos.md) y los conteos por paso en [`docs/bitacora_etl.md`](docs/bitacora_etl.md).

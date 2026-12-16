# PyAppy-ML-Consultora

**PyAppy ML Consultora** fue contratada por un cliente de Pakistán, que proporcionó un dataset de su e-commerce para desarrollar un sistema de recomendación. El proyecto se enfoca en clientes de perfil intermedio con potencial para convertirse en clientes de alto perfil y busca impulsar su recurrencia de compra.

**App en línea:** [abrir la app de Streamlit](https://pyappy-ml-consultora-5daxfaqvzk9hhc8kw3n4pz.streamlit.app/): recomendaciones por cliente, resultados del modelo y página para clientes nuevos.

## Estructura del proyecto

```text
PyAppy-ML-Consultora/
├── app/
│   ├── ejemplos/
│   │   ├── cliente_celular.xlsx
│   │   ├── cliente_notebook_y_celular.xlsx
│   │   └── cliente_ropa.xlsx
│   ├── pages/
│   │   └── cliente_nuevo.py
│   └── streamlit_app.py
├── data/
│   ├── processed/
│   │   ├── .gitkeep
│   │   └── transacciones_sin_distribuidores.parquet
│   └── raw/
│       └── .gitkeep
├── docs/
│   ├── .gitkeep
│   ├── bitacora_etl.md
│   ├── decisiones_etl.md
│   ├── diccionario_datos.md
│   ├── guia_ejecucion.md
│   ├── mlflow_y_streamlit.md
│   └── modelado.md
├── models/
│   └── recomendador.pkl
├── notebooks/
│   ├── images/
│   │   ├── pagina-01.png
│   │   ├── pagina-02.png
│   │   ├── pagina-03.png
│   │   ├── pagina-04.png
│   │   ├── pagina-05.png
│   │   ├── pagina-06.png
│   │   ├── pagina-07.png
│   │   ├── pagina-08.png
│   │   ├── pagina-09.png
│   │   ├── pagina-10.png
│   │   ├── pagina-11.png
│   │   ├── pagina-12.png
│   │   ├── pagina-13.png
│   │   ├── pagina-14.png
│   │   ├── pagina-15.png
│   │   ├── pagina-16.png
│   │   ├── pagina-17.png
│   │   ├── pagina-18.png
│   │   ├── pagina-19.png
│   │   ├── pagina-20.png
│   │   ├── pagina-21.png
│   │   ├── pagina-22.png
│   │   ├── pagina-23.png
│   │   ├── pagina-24.png
│   │   ├── pagina-25.png
│   │   ├── pagina-26.png
│   │   ├── pagina-27.png
│   │   ├── pagina-28.png
│   │   ├── pagina-29.png
│   │   ├── pagina-30.png
│   │   ├── pagina-31.png
│   │   ├── pagina-32.png
│   │   ├── pagina-33.png
│   │   ├── pagina-34.png
│   │   └── pagina-35.png
│   ├── .gitkeep
│   ├── 01_ETL.ipynb
│   ├── 02_EDA.ipynb
│   ├── 03_modelado.ipynb
│   └── Readme EDA.md
├── powerbi/
│   └── proyectofinal.pbix
├── reports/
│   ├── clientes_nuevos
│   ├── comparacion_pareada
│   ├── grilla_validacion
│   ├── hit_por_recencia
│   ├── linea_base
│   └── metricas_modelos
├── src/
│   ├── .gitkeep
│   ├── __init__.py
│   ├── entrenar.py
│   ├── limpieza.py
│   └── recomendador.py
├── tests/
│   ├── test_limpieza.py
│   └── test_recomendador.py
├── .gitignore
├── pytest.ini
├── README.md
└── requirements.txt
```

Para realizar este trabajo se emplea el siguiente dataset: [Pakistan's Largest E-Commerce Dataset (Kaggle)](https://www.kaggle.com/datasets/zusmani/pakistans-largest-ecommerce-dataset).

**Para instalar y ejecutar el proyecto:** ver la [guía de ejecución](docs/guia_ejecucion.md).

## Índice

1. [Estructura del proyecto](#estructura-del-proyecto)
2. [ETL: hallazgos principales](#etl-hallazgos-principales)
3. [EDA](#eda)
   - [La idea central](#la-idea-central)
   - [Los datos en números](#3-los-datos-en-números)
   - [Exclusión de distribuidores](#exclusión-de-distribuidores)
   - [Los tres perfiles de cliente](#los-tres-perfiles-de-cliente)
   - [Línea de base](#línea-de-base)
   - [Otros hallazgos del negocio](#otros-hallazgos-del-negocio)
   - [Desafíos para el recomendador](#desafíos-para-el-recomendador)
   - [Ingeniería de variables](#ingenieria-de-variables)
   - [Archivos generados](#archivos-generados)
   - [Riesgos y puntos a tener en cuenta](#riesgos-y-puntos-a-tener-en-cuenta)
4. [Power Bi para Exponer Hallazgos del EDA](#power-bi-para-exponer-hallazgos-del-eda)
5. [Modelado](docs/modelado.md): cómo funciona el recomendador, métricas y resultados
6. [MLflow y clientes nuevos](docs/mlflow_y_streamlit.md): pipeline de entrenamiento, plan de validación (α y β) y prueba con clientes que el modelo nunca vio
7. [App de Streamlit](https://pyappy-ml-consultora-5daxfaqvzk9hhc8kw3n4pz.streamlit.app/) ([cómo correrla localmente](docs/guia_ejecucion.md#app-de-streamlit)): recomendaciones por cliente, resultados del modelo y página para clientes nuevos
8. [Glosario rápido](#glosario-rápido)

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


## EDA

El EDA se centra en tres aspectos:

1. **Entender los datos**: qué hay, qué calidad tienen y qué patrones muestran.
2. **Agrupar a los clientes en tres perfiles** según cuántas veces compran.
3. **Preparar las variables** (la "materia prima") que va a usar el recomendador.

---

## La idea central

> **Quien más gasta no es quien compra más caro, sino quien compra más veces.**

El ticket promedio de un cliente de alto perfil y el de un cliente intermedio es casi igual (PKR 1.717 vs. 1.738). La diferencia está en la **frecuencia**: el alto perfil hace 7 pedidos y el intermedio, 2.

Por eso el recomendador debe apuntar a **generar nuevos pedidos**, no a vender productos más caros.

---

## 3. Los datos en números

| Indicador | Valor |
|---|---|
| Período analizado | Julio 2016 a agosto 2018 |
| Transacciones (líneas) iniciales | 582.701 (407.145 pedidos, 115.251 clientes) |
| Solo compras válidas | 314.565 líneas, 206.452 pedidos, 79.946 clientes |
| **Base final de trabajo** (sin distribuidores) | **78.122 clientes, 147.333 pedidos, 213.768 líneas válidas** |
| Clientes que compraron una sola vez | 66,1 % |
| Productos (SKU) en el catálogo | 53.638 |

**Compra válida** significa que la transacción terminó en una venta real (estados `complete`, `received`, `closed`, `paid`, `cod` o `exchange`). Solo el 50,6 % de las transacciones lo son: el 37,7 % se cancela y el 11,6 % se reembolsa. El modelo aprende **solo de compras válidas**.


## Exclusión de Distribuidores

Algunos clientes compraban como **revendedores** y distorsionaban todo: compran con otra lógica, en otras cantidades y con más variedad que un consumidor final.

No alcanza con mirar el ticket (de hecho, el ticket mediano de un distribuidor es igual o menor al de un cliente común). Se usaron **cinco señales**, cada una calculada con el percentil 97 como umbral:

| Señal | Umbral |
|---|---|
| Frecuencia (pedidos) | 10 o más |
| Variedad de productos | 15 o más SKUs |
| Gasto total | PKR 106.658 o más |
| Unidades en un solo pedido | 8 o más |
| Variedad de categorías | 5 o más |

##**Regla de clasificación:**
- 0 o 1 señal → **Individual**
- 2 señales → **Zona gris** (se mantiene, marcada con `zona_gris`)
- 3 o más señales → **Distribuidor probable** (se excluye)
- Regla dura: cualquier pedido de **50 unidades o más** lo convierte en distribuidor probable.

Se comprobó que la regla funcionaba con dos pruebas independientes: un agrupamiento automático (K-Means) que no conocía la regla y aun así aisló a los clientes más activos, y la comparación de variables que la regla no usó (meses activos, canal de pago, cancelaciones), donde los distribuidores también se diferenciaban. Además, 24 de las 26 cuentas internas de la tienda quedaron como Individual: no se confundió al personal con distribuidores.

Finalmente, se sacó de la base de datos solo el **2,3 % de los clientes**, pero casi **un tercio del volumen**. Eso muestra cuánto habrían sesgado el aprendizaje del modelo.

---

## Los Tres Perfiles de Cliente

Se clasificó a cada cliente según su cantidad de **pedidos válidos**, porque mide **recurrencia**, que es justamente lo que el negocio quiere aumentar.

| Perfil | Regla | % de clientes | % del gasto | Rol |
|---|---|---|---|---|
| **Bajo perfil** | 1 pedido | 66,1 % | 24,6 % | Poco interés directo: aún no hay recurrencia que fidelizar |
| **Intermedio** | 2 a 4 pedidos | 27,2 % | **39,5 %** | **Target**: ya repitieron, son a quienes hay que empujar |
| **Alto perfil** | 5 o más pedidos | 6,7 % | 35,9 % | **Meta**: que los intermedios lleguen acá |

Datos para recordar:
- El intermedio es el grupo que **más gasta en total** y el de mayor margen de crecimiento.
- El alto perfil gasta **4,3 veces más** que un intermedio (mediana de PKR 23.850 vs. 5.492).
- Pasar de 4 a 5 pedidos coincide con un salto en variedad de productos y de categorías.

> **Aclaración honesta:** los perfiles son un continuo, no grupos que existan "naturalmente". Los cortes 1 / 2-4 / 5+ tienen respaldo en los datos, pero son una **decisión de negocio**.

---
## Línea de base

Se tomó una foto al 28 de febrero de 2018 y se miró qué pasó unos 6 meses después.

**Solo el 3,9 % de los clientes intermedios llegó a alto perfil** (668 de 17.124). Ese es el número a superar.

Lo más importante es la **recencia** (hace cuánto compró por última vez):

| Días desde la última compra | % que llega a alto perfil |
|---|---|
| 30 días o menos | **15,2 %** |
| 31 a 90 días | 7,2 % |
| 91 a 180 días | 4,0 % |
| Más de 180 días | **1,3 %** |

Más de la mitad de los intermedios (8.873 de 17.124) lleva más de 180 días sin comprar.

**Qué significa:** el recomendador rinde sobre clientes **activos**. A los intermedios "dormidos" les corresponde una acción de **reactivación**, que también se puede hacer a partir de recomendación del producto.

---

## Otros hallazgos del negocio

- **Compras chicas:** el 90 % de los pedidos tiene 3 líneas o menos, y el 89,6 % de las líneas es de una sola unidad.
- **Estacionalidad:** hay un pico fuerte en **noviembre** (posiblemente campañas tipo 11.11 o Black Friday) y otro menor en febrero-marzo de 2018.
- **El método de pago pesa más que el producto:** según la categoría, entre el 31 % y el 71 % de las transacciones termina en venta; según el método de pago, entre el 1 % y el 82 %. Contra entrega (70 %) y crédito del cliente (82 %) casi siempre se concretan; muchos pagos online se cancelan (solo 18-29 % se concreta).
- **Cambio en los medios de pago:** el contra entrega bajó del 68-90 % al 46-60 % desde el cuarto trimestre de 2017.
- **Concentración del gasto:** el 1 % de los clientes concentra el 31 % del gasto y el 10 %, el 73 %.

---

## Desafíos para el Recomendador

| Desafío | Dato | Qué implica |
|---|---|---|
| **Arranque en frío** | El 66,1 % compró una sola vez; el 44 % compró un único producto en una sola unidad | Hay muy poca historia de la mayoría de los clientes |
| **Matriz muy rala** | Densidad de 0,0045 % en la matriz cliente × producto | Casi no hay cruces entre clientes y productos |
| **Catálogo efímero** | El 59,9 % de los productos se vende en un solo día; solo el 12,6 % vendió en los últimos 90 días | No sirve recomendar productos que ya no se venden |
| **Cola larga** | El 86,7 % de los productos tiene menos de 5 compradores | El enfoque "quien compró A compró B" solo tiene señal para menos de la mitad de los clientes |
| **Pedidos chicos** | La mayoría tiene 1 línea | La co-compra dentro de un mismo pedido es una señal escasa |

## Ingenieria de Variables

Se generaron tres tablas, todas sin distribuidores:

| Tabla | Una fila por... | Para qué sirve |
|---|---|---|
| `interacciones` | Cliente × producto | Registrar qué compró cada cliente (190.129 pares) |
| `items_features` | Producto | Popularidad, calidad, vigencia |
| `clientes_features` | Cliente | Perfil, RFM, cercanía a la meta, 47 columnas |

Decisiones técnicas, explicadas simple:
- **Feedback implícito:** no hay calificaciones, así que "compró" cuenta como señal de gusto. Se usa `log1p(unidades)` para que las compras de muchas unidades no dominen.
- **Peso por antigüedad:** `exp(−días / 90)` da más importancia a lo reciente (la influencia se reduce a la mitad cada ~90 días).
- **Tasas de cancelación y reembolso suavizadas:** evita conclusiones exageradas en productos con pocas ventas.
- **Distancia a la meta:** `pedidos_para_alto_perfil` mide cuántos pedidos le faltan a cada cliente para llegar a 5.
- **Recompra:** solo el 7,2 % de las interacciones repite el mismo producto (9,9 % en intermedios, 15,1 % en alto perfil). Predomina el **descubrimiento** sobre la repetición.

---

## Archivos generados

| Archivo | Contenido |
|---|---|
| `transacciones_sin_distribuidores.parquet` | Transacciones + variables de cliente |
| `clientes_features.parquet` | Variables por cliente (47 columnas) |
| `items_features.parquet` | Variables por producto |
| `interacciones.parquet` | Pares cliente × producto |
| `distribuidores_excluidos.parquet` | Detalle de los 1.824 distribuidores (guardado para futuros proyectos) |

El notebook incluye validaciones automáticas: que los cruces no cambien la cantidad de filas, que las claves sean únicas, que los perfiles sean coherentes con los pedidos, que no haya nulos y que no quede ningún distribuidor en las tablas finales.

---

## Riesgos y puntos a tener en cuenta

- **Los distribuidores se detectan con una regla de umbrales.** Conviene validar una muestra con el negocio. La zona gris se parece a los distribuidores en algunos aspectos.
- **Los cortes de perfil son una decisión de negocio**, no una división natural.
- **El 3,9 % de conversión es una referencia, no un efecto causal.** Parte se explica por un efecto cohorte: los clientes que convierten son más nuevos, ya gastaban más y pagaban menos contra entrega.
- **Categoría "Desconocida":** el 88 % de sus ventas es de 2016. Es un problema de calidad de datos, no un tipo de producto.
- **Los productos son códigos opacos:** sin nombre, marca o descripción es más difícil manejar productos nuevos. Conseguir esos atributos mejoraría mucho las recomendaciones.
- **A futuro:** conviene estructurar la base en un Data Warehouse que separe bien las ventas de consumidores finales y las de distribuidores.

Para más información del EDA, puede consultar [aquí](notebooks/Readme%20EDA.md).

---



## Power Bi para Exponer Hallazgos del EDA

Esta sección presenta exclusivamente los hallazgos más importantes del EDA después de excluir a los distribuidores. Dada la extensión del dataset, el dashboard reúne una selección de los resultados principales. Para consultar el análisis completo, se puede visitar el [Eda Readme](notebooks/Readme%20EDA.md), citado anteriormente.

Este dashboard se expuso durante la segunda reunión del proyecto, tal como indica la leyenda de la portada. Su objetivo fue comunicar los principales hallazgos del análisis exploratorio de datos (EDA) y aportar contexto para el desarrollo del recomendador.

Las primeras tres páginas del dashboard son imágenes exportadas de Canva. Se incorporaron para mantener la coherencia visual con las presentaciones de los demás expositores y facilitar la continuidad de la exposición.

En las tablas se tomó como referencia el verde oscuro de la bandera de Pakistán. Se ajustó ligeramente el tono para mejorar el contraste sobre el fondo oscuro y favorecer la legibilidad de los elementos visuales.

Se utilizó Arial en los textos de Power BI por ser la tipografía más similar a la empleada en los diseños de Canva, lo que ayuda a mantener la continuidad visual entre las páginas del informe.

### Diagrama entidad-relación del modelo

La base de origen tiene una estructura transaccional, propia de sistemas OLTP (*Online Transaction Processing*). En Power BI, la tabla `transacciones_sin_distribuidores` conserva el detalle de las líneas de compra y constituye la base del análisis.

Las demás tablas se prepararon como apoyo para construir las visualizaciones. Algunas resumen indicadores o transiciones de clientes y otras proporcionan opciones para los segmentadores. Su presencia responde a las necesidades analíticas del dashboard.

El siguiente DER representa las seis tablas de la vista del modelo de Power BI y sus relaciones. Se muestran las columnas relevantes para interpretar los vínculos.

```mermaid
erDiagram
    EDAPerfiles {
        string Perfil
        string PerfilClienteClave
    }
    transacciones_sin_distribuidores {
        int64 customer_id
        string perfil_cliente
        datetime customer_since
        datetime created_at
    }
    EDATransicionesPerfil {
        int64 customer_id
        datetime FechaEntradaAlto
    }
    CatalogoInsights {
        string Indicador
        double Porcentaje
    }
    CoCompraInsight {
        string Indicador
        double Porcentaje
    }
    EDAPeriodoAnalisis {
        int Dias
        string Periodo
    }
    EDAPerfiles ||..o{ transacciones_sin_distribuidores : "perfil · activa"
    EDATransicionesPerfil ||..o{ transacciones_sin_distribuidores : "customer_id · inactiva"
```

`EDAPerfiles` se relaciona con las transacciones mediante la clave normalizada `PerfilClienteClave`. La relación por `customer_id` con `EDATransicionesPerfil` permanece inactiva para evitar que el conjunto de clientes que alcanzaron el perfil alto filtre automáticamente las transacciones.

Power BI mantiene además dos tablas de fecha locales y una plantilla interna ocultas. Se omiten del DER para reflejar las seis tablas de la vista del modelo.

`CatalogoInsights` y `CoCompraInsight` contienen indicadores resumidos. `EDAPeriodoAnalisis` funciona como selector independiente de períodos y sus valores se utilizan en las medidas DAX. Estas tres tablas no tienen relaciones físicas con las demás.

### EDA 1 — Segmentación de Clientes y Métricas-Objetivo para el Recomendador

Esta página presenta la segmentación de clientes y el criterio que sustenta la división en perfiles. Su propósito es contextualizar las diferencias de comportamiento de compra entre los segmentos y explicar por qué resulta útil analizarlos por separado al diseñar el recomendador.

También establece una tasa de conversión de referencia para el paso del perfil intermedio al alto. Este porcentaje funciona como objetivo de comparación para evaluar si el sistema de recomendación logra superar la conversión natural observada. De este modo, la página conecta el análisis exploratorio con una métrica de éxito para el proyecto.

#### La participación y el gasto bruto no están relacionados

Se construyó un gráfico de columnas agrupadas con los perfiles bajo, intermedio y alto en el eje horizontal. Para cada perfil se comparan dos medidas porcentuales, la participación sobre el total de clientes y la participación sobre el gasto bruto. Ambas series comparten una escala porcentual, lo que permite apreciar las diferencias entre sus distribuciones.

El perfil bajo concentra el 66,1 % de los clientes, en línea con el predominio de compradores de un solo pedido. El gráfico resume esa concentración por perfil. La mediana de un pedido, el 44,2 % de clientes con un único pedido de un producto y una unidad, el percentil 99 de 10 pedidos y el máximo de 157 provienen del análisis de frecuencia y detalle de compra.

El perfil intermedio reúne el 27,2 % de los clientes y el 39,5 % del gasto bruto. El perfil alto representa el 6,7 % de los clientes y el 35,9 % del gasto. La comparación permite identificar la relevancia económica del segmento intermedio y justificar su elección como público objetivo del recomendador.

La frecuencia de compra y los tickets medianos complementan la lectura del gráfico y permiten evaluar si el mayor gasto por cliente se explica principalmente por la recurrencia. El gráfico por sí solo no permite estimar los tickets medianos ni establecer una relación estadística entre las variables.

#### La conversión natural es baja

Se construyó un gráfico de barras horizontales con una única serie que representa la tasa de conversión del perfil intermedio al alto. La medida DAX identifica a los clientes que tenían entre dos y cuatro pedidos válidos al inicio de una ventana de 180 días y calcula qué proporción alcanzó su quinta compra durante esa ventana.

Un segmentador permite seleccionar 30, 60, 90 o 180 días de recencia, además de la opción Total. Cada plazo incluye a los clientes cuya última compra previa al inicio de la ventana ocurrió dentro de ese límite. La barra se actualiza con la selección y mantiene una escala fija del 0 al 20 %, lo que facilita comparar las tasas entre selecciones.

La conversión general fue del 3,9 %. Al considerar a quienes habían comprado en los últimos 30 días, la tasa ascendió al 15,2 %. El análisis complementario registró un 1,3 % entre quienes llevaban más de 180 días sin comprar y un 11 % entre quienes ya acumulaban cuatro pedidos. Estos últimos resultados ayudan a interpretar el papel de la recencia y la frecuencia, y sirven de contexto para definir la conversión de referencia del recomendador.

### EDA 2 — Tendencia Estacional y Demanda Relativa de las Categorías de Productos

Esta página reúne las métricas de demanda por categoría y su evolución temporal que resultaron indispensables para diseñar el sistema de recomendación. Su objetivo es identificar qué categorías concentran una mayor proporción de la demanda y cómo varía su comportamiento a lo largo del tiempo.

El análisis permite contextualizar la popularidad de los productos dentro de cada categoría y considerar los patrones estacionales al definir estrategias de recomendación. Así, las decisiones de diseño se apoyan en el comportamiento observado de las compras.

#### La demanda se concentra en unas pocas categorías

Se construyó un gráfico de barras horizontales que compara la participación de cada categoría sobre el total de líneas de la base. La medida divide el número de líneas de cada categoría por el total de líneas y expresa el resultado como porcentaje. El segmentador permite explorar categorías específicas.

*Mobiles & Tablets* representa el 21,9 % de las líneas, *Men’s Fashion* el 16,8 % y *Women’s Fashion* el 10,8 %. En conjunto concentran aproximadamente el 49,5 % de la demanda medida en líneas. La longitud de las barras permite reconocer esa concentración y comparar la relevancia relativa de las categorías para el recomendador.

La proporción de líneas válidas dentro de cada categoría es una métrica complementaria. En los datos actuales alcanza el 31,2 % en *Others* y el 44,7 % en *Books*. El gráfico de participación muestra la distribución de todas las líneas y la tasa de validez se obtiene dividiendo las líneas válidas de cada categoría por sus líneas totales.

#### Hay estacionalidad marcada, especialmente en noviembre

Se construyó un gráfico de líneas con el mes y el año en el eje horizontal, ordenados cronológicamente. El eje vertical suma el monto de las líneas (`monto_linea`) de cada mes. Esta representación permite observar los picos de actividad y comparar su magnitud a lo largo del período. El segmentador de categorías permite explorar cómo cambia el patrón temporal según la categoría seleccionada.

Noviembre registró 25.038 líneas válidas en 2016 y 37.380 en 2017. Al sumar el monto bruto de las líneas válidas, noviembre de 2017 alcanzó aproximadamente 6,2 veces el valor de noviembre de 2016. Estos resultados complementan la lectura de los picos del gráfico y permiten considerar la estacionalidad de las categorías más demandadas al diseñar el recomendador.

La serie dibujada utiliza `monto_linea`. Los recuentos de líneas válidas y la comparación de monto bruto corresponden a cálculos complementarios con el filtro de compra válida.

### EDA 3 — Otros insights de importancia

Esta página reúne hallazgos complementarios que ayudan a evaluar la utilidad del recomendador y a orientar las decisiones del equipo de marketing. Aunque estos resultados no intervienen directamente en el entrenamiento del modelo, aportan contexto sobre el comportamiento de compra y las oportunidades de aplicación del sistema.

Su propósito es ampliar la interpretación de los resultados del EDA y facilitar la identificación de acciones comerciales que puedan aprovechar la información disponible.

#### El método de pago está fuertemente asociado a la concreción de la compra

Se construyó un gráfico de barras horizontales que compara la proporción de operaciones válidas por método de pago. La medida DAX divide el número de pedidos válidos por el total de pedidos distintos de cada método. La longitud de las barras permite identificar diferencias en la tasa de concreción.

En la base actual, el 47,8 % de las operaciones fue válido, el 39,5 % se canceló y el 12,6 % se reembolsó. Una pequeña proporción corresponde a otros estados. La tasa de validez alcanza el 66,7 % en contra entrega (`cod`) y el 78,7 % con crédito del cliente (`customercredit`). Entre los métodos online, por ejemplo, se observa un 18,8 % en `ublcreditcard` y un 28,4 % en `internetbanking`.

Estas diferencias permiten al equipo de marketing identificar métodos que merecen un análisis adicional del proceso de compra. La asociación observada es descriptiva y por sí sola no demuestra causalidad.

#### La señal de co-compra es escasa a nivel de producto

Se construyó un gráfico de barras horizontales a partir de la tabla `CoCompraInsight`, que contiene tres porcentajes calculados previamente. Cada barra representa un indicador y utiliza una escala porcentual común para facilitar su comparación.

La densidad de la matriz cliente–SKU es del 0,0045 %, frente al 9,1 % de la matriz cliente–categoría. La primera barra resulta muy pequeña porque apenas una fracción de las combinaciones posibles entre clientes y productos registra interacciones. La recompra del mismo SKU alcanza el 7,2 %, lo que complementa la lectura con una señal de baja repetición.

La diferencia de densidad sugiere que la información a nivel de categoría es más abundante. Para el recomendador, estos hallazgos respaldan la incorporación de señales de categoría y popularidad junto con la información de producto, dado que una estrategia basada exclusivamente en co-compras entre SKU tendría evidencia limitada.

Puede consultar ese Power Bi aquí: [powerbi/proyectofinal.pbix](powerbi/proyectofinal.pbix).

---

## Glosario rápido

| Término | Qué significa |
|---|---|
| **EDA** | Análisis exploratorio: revisar los datos antes de modelar para entender qué hay |
| **SKU** | Código único de un producto |
| **Línea** | Un producto dentro de un pedido (un pedido con 3 productos tiene 3 líneas) |
| **Ticket** | Monto total de un pedido |
| **Mediana** | El valor del medio; describe mejor al cliente típico que el promedio cuando hay valores extremos |
| **Percentil 97** | Valor que supera el 97 % de los casos |
| **RFM** | Recencia, Frecuencia y Monto: tres medidas clásicas del valor de un cliente |
| **Arranque en frío (cold start)** | Cuando se sabe muy poco de un cliente o producto y es difícil recomendar |
| **Filtrado colaborativo** | Recomendar según lo que compraron clientes parecidos |
| **Lift** | Cuánto más (o menos) se compran dos categorías juntas respecto del azar; mayor a 1 = se asocian |
| **Efecto cohorte** | Diferencias que vienen de cuándo se captó a los clientes, no de algo que hizo el negocio |
| **PKR** | Rupia pakistaní, la moneda de los datos |



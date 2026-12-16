# Indice

Para facilitar la lectura de este documento, se añaden estas referencias rápidas a cada sección del documento.

- [1. Resumen ejecutivo](#section-1)
- [2. Contexto, objetivos y convenciones](#section-2)
  - [2.1. Objetivos del EDA](#section-2-1)
  - [2.2. Convenciones del notebook](#section-2-2)
- [3. Primer vistazo al dataset](#section-3)
  - [3.1. Estructura](#section-3-1)
  - [3.2. Diccionario de variables](#section-3-2)
  - [3.3. Estadísticas descriptivas y primeras señales de alerta](#section-3-3)
- [4. Detección y exclusión de distribuidores](#section-4)
  - [4.1. Por qué hacerlo](#section-4-1)
  - [4.2. La evidencia: quiénes son los que más gastan](#section-4-2)
  - [4.3. Cómo se definió la regla](#section-4-3)
  - [4.4. Validación de la regla](#section-4-4)
  - [4.5. Decisión para la Zona Gris](#section-4-5)
- [5. Tablas base sin distribuidores](#section-5)
- [6. Análisis univariado](#section-6)
  - [6.1. Variables categóricas](#section-6-1)
  - [6.2. Variables numéricas por línea](#section-6-2)
  - [6.3. Variables a nivel pedido](#section-6-3)
  - [6.4. Evolución en el tiempo](#section-6-4)
  - [6.5. Clientes: recurrencia y variedad](#section-6-5)
  - [6.6. Banderas de calidad de datos](#section-6-6)
- [7. Análisis bivariado](#section-7)
  - [7.1. ¿Qué termina en compra válida?](#section-7-1)
  - [7.2. Precio y cantidad por categoría](#section-7-2)
  - [7.3. Descuentos y códigos de comisión](#section-7-3)
  - [7.4. Estacionalidad y mezcla de pagos](#section-7-4)
  - [7.5. Correlaciones a nivel línea](#section-7-5)
- [8. Análisis multivariado](#section-8)
  - [8.1. Estructura conjunta de las variables por cliente](#section-8-1)
  - [8.2. Categoría y método de pago combinados](#section-8-2)
- [9. Segmentación de clientes por perfil](#section-9)
  - [9.1. ¿Tienen sentido los cortes?](#section-9-1)
  - [9.2. Resultado de la segmentación](#section-9-2)
  - [9.3. ¿Cuántos intermedios llegan a alto perfil sin recomendador?](#section-9-3)
- [10. Variables derivadas para el recomendador](#section-10)
  - [10.1. Decisiones de diseño](#section-10-1)
  - [10.2. Interacciones cliente × SKU](#section-10-2)
  - [10.3. Variables de producto](#section-10-3)
  - [10.4. Variables de cliente](#section-10-4)
  - [10.5. Dispersión, cola larga y arranque en frío](#section-10-5)
  - [10.6. Co-compra entre categorías (lift)](#section-10-6)
  - [10.7. Archivos generados](#section-10-7)
- [11. Conclusiones y próximos pasos](#section-11)
  - [11.1. Hallazgos clave](#section-11-1)
  - [11.2. Decisiones para el modelado](#section-11-2)
  - [11.3. Registro de decisiones](#section-11-3)
  - [11.4. Riesgos y pendientes](#section-11-4)

Readme EDA · Perfiles de cliente y sistema de recomendación




Análisis exploratorio: perfiles de
cliente y variables para el
sistema de recomendación

<a name="section-1"></a>
## 1. Resumen ejecutivo

Este documento resume los hallazgos elucidados al explorar los datos de ventas y las decisiones
tomamos a partir de ello. El objetivo final es construir un sistema de recomendación que ayude a que
los clientes con potencialidad a convertirse en clientes de alto valor compren más veces. Para eso, el
EDA persigue tres metas: entender el dataset, segmentar a los clientes en tres perfiles según su
recurrencia y construir las variables que alimentarán al recomendador.

La idea central es simple: quien más gasta no es quien compra más caro, sino quien compra más
veces. Por eso el recomendador debe enfocarse en generar nuevos pedidos, y no en vender productos
más costosos.
Cifras clave del análisis
 Indicador                                    Valor                              Comentario
 Transacciones (líneas) iniciales            582.701           407.145 pedidos y 115.251 clientes
 Compras válidas (dataset completo)       314.565 líneas       206.452 pedidos y 79.946 clientes
 Distribuidores excluidos                 1.824 clientes       2,3 % de los clientes; 32 % de las líneas válidas
 Base final de trabajo                   78.122 clientes       147.333 pedidos y 213.768 líneas válidas
 Clientes que compraron una sola vez         66,1 %            Problema severo de "arranque en frío"
 Distribución de perfiles               66,1 / 27,2 / 6,7 %    Bajo / Intermedio / Alto perfil
 Conversión natural Intermedio → Alto         3,9 %            Línea de base en ~6 meses, sin recomendador
 SKUs (productos) en el catálogo             53.638            86,7 % con menos de 5 compradores
 Densidad de la matriz cliente × SKU        0,0045 %           Extremadamente rala



Los hallazgos más importantes
  1. Detección y exclusión de distribuidores. 1.824 clientes (2,3 %) compraban como
     revendedores y distorsionaban el análisis. Se guardaron aparte para futuros proyectos.
  2. La base es muy pequeña en actividad. Dos de cada tres clientes compraron una sola vez y casi
     la mitad compró un único producto en una única unidad.
  3. El perfil intermedio es el que más gasta en total (39,5 % del gasto), y el alto perfil gasta 4,3
     veces más que un intermedio con el mismo ticket: la diferencia es la frecuencia. Este perfil, el
     intermedio, es además el target.
  4. Sin recomendador, solo el 3,9 % de los intermedios llega a alto perfil; la probabilidad se
     dispara si compraron hace menos de 30 días (15,2 %) y cae al 1,3 % si llevan más de 180 días
     sin comprar.



                                             Página 1 de 35

![](images/pagina-01.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



  5. El catálogo es efímero: el 59,9 % de los productos se vende en un solo día y solo el 12,6 %
     tuvo ventas en los últimos 90 días.
  6. Hay estacionalidad por categoría (picos en noviembre) y un cambio en los medios de pago; el
     método de pago explica gran parte de las cancelaciones.



<a name="section-2"></a>
## 2. Contexto, objetivos y convenciones



<a name="section-2-1"></a>
### 2.1. Objetivos del EDA

  1. Entender el dataset: diccionario de variables y análisis univariado, bivariado y multivariado.
  2. Segmentar a los clientes en tres perfiles según su recurrencia (perfil_cliente).
  3. Construir las variables derivadas que usará el sistema de recomendación.


<a name="section-2-2"></a>
### 2.2. Convenciones del notebook

Para evitar confusiones, el notebook usa siempre los mismos nombres. Vale la pena tenerlos presentes
al leer este documento:

 Nombre                                                         Qué representa
                           Dataset completo, antes de excluir distribuidores. Solo se usa en la sección de detección
 df0 / v0
                           de distribuidores.
                           Dataset sin distribuidores. v contiene solo las compras válidas (es_compra_valida), que
 df / v
                           es lo que el modelo aprende.
                           Tabla a nivel pedido. El ticket se calcula aquí (grand_total una sola vez por
 ped
                           increment_id), nunca sumando por línea.
 cli                       Tabla a nivel cliente, solo con clientes que tienen al menos una compra válida.





<a name="section-3"></a>
## 3. Primer vistazo al dataset



<a name="section-3-1"></a>
### 3.1. Estructura

Cada registro es una línea de pedido (un producto dentro de un pedido), por lo que un pedido con
varios artículos ocupa varias filas. El dataset tiene 582.701 registros y 24 columnas, sin valores
nulos, lo que confirma que el proceso ETL previo fue prolijo.

 Alcance                                           Líneas                   Pedidos                    Clientes
 Todas las transacciones                                  582.701                   407.145                    115.251
 Solo compras válidas                                     314.565                   206.452                       79.946




<a name="section-3-2"></a>
### 3.2. Diccionario de variables

Este dataset no incluía su respectivo diccionario. Aún así, los nombres utilizados como indicadores en
las columnas son conceptos ampliamente difundidos y utilizados en marketing, por lo que se pudo
interpretar su contenido. Se aclara, aún así, el significado de cada columna:




                                                    Página 2 de 35

![](images/pagina-02.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 Variable                                                              Descripción
 item_id, customer_id, increment_id      Identificadores del producto, del cliente y del pedido.
 customer_since, created_at, anio_mes    Mes de alta del cliente, fecha de la transacción y período AAAA-MM.
                                         Estado de la transacción. Es válida si es complete, received, closed,
 status, es_compra_valida
                                         paid, cod o exchange.
                                         Código del producto y su categoría ("Desconocida" si no se pudo
 sku, category_name_1
                                         imputar).
 price, qty_ordered, discount_amount     Precio unitario (PKR), unidades de la línea y descuento de la línea.
                                         Precio × cantidad; monto neto de la línea; total del pedido (repetido en
 monto_bruto, monto_linea, grand_total
                                         cada línea).
 payment_method                          Método de pago (cod = contra entrega).
 uso_codigo_comision                     La línea tenía código de comisión de ventas (vendedor o afiliado).
 precio_cero, descuento_inconsistente,   Banderas de calidad de datos (precio 0; descuento mayor al bruto; total
 grand_total_negativo, qty_atipica       negativo; más de 100 unidades).
                                         Cliente con al menos 30 % de compras de productos de prueba
 cuenta_interna_probable
                                         (probable cuenta de la tienda).




<a name="section-3-3"></a>
### 3.3. Estadísticas descriptivas y primeras señales de alerta

El período cubre desde julio de 2016 hasta agosto de 2018. Las estadísticas básicas muestran un
patrón repetido: la media está muy por encima de la mediana, señal de distribuciones sesgadas
hacia la derecha por unos pocos valores extremos.
Importes: promedio frente a mediana (dataset completo, PKR)
 Variable                                Promedio                     Mediana                      Máximo
 price                                            6.367,64                          900                   1.012.626
 monto_bruto                                      7.198,65                          999                   8.944.000
 monto_linea                                      6.735,78                          945                   8.944.000
 grand_total                                      8.555,46                    1.976,25                  17.888.000


    Precio: mediana de PKR 900 contra media de 6.368, con un máximo superior al millón. Merece
     una revisión específica.
    Cantidad: al menos el 75 % de las líneas es de una sola unidad, pero hay pedidos de hasta
     1.000 unidades. Sugiere compras mayoristas o de distribuidores.
    Descuento: la mediana es cero (más de la mitad no tiene descuento) y el máximo llega a
     90.300.
    Total del pedido: el máximo de grand_total (17.888.000) duplica al de monto_bruto (8.944.000),
     lo que apunta a pedidos grandes o con varias líneas.

  Decisión
  Estos valores extremos no se tratan como errores. Se investigan con una hipótesis concreta: hay
  clientes que compran como distribuidores. La siguiente sección define cómo identificarlos.




                                                Página 3 de 35

![](images/pagina-03.png)

Readme EDA · Perfiles de cliente y sistema de recomendación





<a name="section-4"></a>
## 4. Detección y exclusión de distribuidores



<a name="section-4-1"></a>
### 4.1. Por qué hacerlo

Un recomendador para consumidores finales no debe aprender de revendedores: compran con otra
lógica, en otras cantidades y con otra variedad. Un distribuidor no se define solo por un ticket alto
(quien compra un celular también lo tiene), sino por una combinación de señales: compra seguido,
variado, en cantidad y con gasto acumulado muy alto.


<a name="section-4-2"></a>
### 4.2. La evidencia: quiénes son los que más gastan

Al revisar los 12 clientes con mayor gasto bruto, la mayoría se comporta como distribuidor, no como
consumidor: 7 de los 12 hicieron entre 403 y 844 pedidos, estuvieron activos entre 11 y 25 meses y
compraron entre 186 y 504 SKUs distintos en 13 a 16 categorías. Cada uno gastó entre PKR 2,3 M y
17,9 M, frente a una mediana de PKR 2.495 del cliente típico.
Los 12 clientes con mayor gasto bruto (dataset completo)
 Cliente           Pedidos       Unidades            Gasto bruto           SKUs           Categ.          Meses
 50387                       1         2.000              17.888.000               2               1               1
 44619                   159             183               3.487.818              66               2               9
 109038                   23              47               3.386.254              27               6               3
 33                      823           1.219               3.043.655            504              15               23
 36                      689             810               2.633.845            494              16               11
 114                     601             795               2.587.236            186              13               18
 800                     495             602               2.515.702            405              13               25
 110215                   14              27               2.508.684              13               1               2
 459                     216             240               2.442.559              86             10               15
 64                      403             528               2.390.063            227              14               21
 806                     844           1.567               2.316.203            339              15               11
 820                     823             984               2.299.908            363              14               17


Llama la atención el cliente 50387: un único pedido de 2.000 unidades. Es el tipo de caso que justifica
la regla dura de "pedido de 50 unidades o más" que se explica más abajo.


<a name="section-4-3"></a>
### 4.3. Cómo se definió la regla

Los percentiles no muestran un punto de corte "natural": la distribución crece de forma continua y
tiene una cola extrema. Por eso se adoptó un criterio convencional, el percentil 97 de cada variable,
como umbral de referencia.
Percentiles de las variables de actividad por cliente (dataset completo)
 Percentil            Pedidos           SKUs             Categorías         Máx. unidades           Gasto bruto
 50 %                            1               1                     1                    1                 2.495
 75 %                            2               3                     2                    2                10.267
 90 %                            4               6                     3                    5                34.320
 95 %                            7              10                     4                    6                68.114


                                                Página 4 de 35

![](images/pagina-04.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 Percentil                Pedidos           SKUs              Categorías            Máx. unidades            Gasto bruto
 97 %                               10                15                      5                       8              106.658
 99 %                               20                30                      8                      12              246.081
 Máximo                        1.665                  620                    16                  2.000            17.888.000


A partir de esos umbrales se construyeron cinco señales binarias. Cada una la cumple cerca del 3 %
de los clientes (4,2 % en categorías, por valores repetidos en el corte):

 Señal                                             Variable                        Umbral (≥)              % que la cumple
 Frecuencia                          n_pedidos                                           10                      3,0 %
 Variedad de SKUs                    skus_distintos                                      15                      3,0 %
 Gasto total                         gasto_bruto                                   PKR 106.658                   3,0 %
 Unidades en un pedido               max_unidades_pedido                                  8                      3,0 %
 Variedad de categorías              n_categorias                                         5                      4,2 %


Las señales están relacionadas entre sí, sobre todo frecuencia y variedad de SKUs (correlación 0,64).
El gasto total es la más independiente (correlaciones de 0,08 a 0,37), lo que respalda la decisión de
combinar varias señales y no clasificar a nadie por superar un solo umbral.

  Regla de clasificación adoptada
  0 o 1 señal: Individual. 2 señales: Zona gris. 3 o más señales: Distribuidor probable.
  Regla dura: cualquier pedido de 50 unidades o más convierte al cliente en Distribuidor probable
  (nadie compra tanto para consumo propio). Solo 40 clientes tienen un pedido así.
  Se excluye únicamente al Distribuidor probable. La zona gris se mantiene.



Clientes según número de señales cumplidas
 Señales                       0               1                2                   3                 4               5
 Clientes                      72.931              3.876            1.331               1.010              612             186


En total hay 3.139 clientes con dos o más señales (alrededor del 4 %). De ellos, 1.824 son
distribuidores probables (1.808 por señales y 16 más por la regla dura).
Resultado de la segmentación (dataset completo)
 Segmento                                 Clientes            % clientes                 % pedidos               % gasto
 Individual                                        76.799                   96,1                  64,9                     66,1
 Zona gris                                          1.323                    1,7                     6,4                   11,2
 Distribuidor probable                              1.824                    2,3                  28,6                     22,7




<a name="section-4-4"></a>
### 4.4. Validación de la regla

Una regla con umbrales es una decisión convencional, así que se verificó con dos pruebas
independientes.



                                                      Página 5 de 35

![](images/pagina-05.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



Validación 1: agrupamiento sin conocer la regla
Se aplicó K-Means sobre variables de actividad (sin el ticket, y sin usar la regla). El índice
*silhouette* fue máximo con k = 2 (0,495): hay una masa de clientes ocasionales y un núcleo activo,
sin segmentos más finos. Con 5 clusters, uno de ellos aísla a los clientes más activos:
Índice silhouette según número de clusters
 k                              2                 3                  4                      5                    6                  7
 Silhouette                         0,495             0,444              0,374                  0,375                0,394              0,384


Perfil de los 5 clusters (medianas)
 Cluster            Clientes                Pedidos           SKUs                 Categ.               % distrib.           % zona gris
 1                            3.804                   9              17                         6                47,3                    20,5
 4                         10.049                     3                  4                      3                    0,1                  4,1
 2                         11.709                     1                  3                      1                    0,1                  1,1
 0                         16.299                     1                  1                      1                    0,0                  0,0
 3                         38.085                     1                  1                      1                    0,0                  0,0


El cluster 1 concentra al 47 % de los distribuidores probables y al 20 % de la zona gris; en los
otros cuatro clusters estos grupos son del 0,1 % o menos. El cluster 0 (16.299 clientes) compró un
solo producto de unas PKR 16.000: ticket alto sin comportamiento de distribuidor, justo lo que la
regla evita marcar.

Validación 2: variables que la regla no usó
Si la regla identifica un comportamiento real, los distribuidores también deberían diferir en variables
que no se emplearon para definirla. Y así ocurre:

 Variable (mediana o promedio)                             Individual                   Zona gris                          Distribuidor
 Meses activos (mediana)                                                      1                              3                             6
 Pedidos por mes activo (mediana)                                            1,0                           2,3                            2,7
 % pago contra entrega                                                    69,5                            45,8                           51,5
 % con código de comisión                                                 10,4                            21,5                           24,5
 Tasa de cancelación (%)                                                  13,8                            23,5                           24,4
 Tasa de reembolso (%)                                                       5,4                           6,6                            9,3
 Cuentas internas probables                                                  24                              1                             1


Un dato tranquilizador: 24 de las 26 cuentas internas quedaron como Individual, es decir, no se
confundió al personal de la tienda con distribuidores. Además, la zona gris se parece a los
distribuidores en canal y fricción (46 % contra entrega, 23,5 % de cancelación), lo que confirma que
las reglas de exclusión son convencionales y no absolutas.




                                                          Página 6 de 35

![](images/pagina-06.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




Figura 1. Concentración del gasto bruto (curva de Pareto). El 1 % de los clientes concentra el 31 % del gasto y el 10 %, el
                                                         73 %.




Figura 2. Mezcla de categorías por segmento (% de líneas). Los distribuidores sobrerrepresentan Superstore (17 % de sus
                                    líneas contra 4 %) y Soghaat (13 % contra 5 %).




                                                      Página 7 de 35

![](images/pagina-07.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




   Figura 3. PCA de los clientes por segmento. Los segmentos se separan hacia la derecha en PC1; la zona gris es una
                                                  transición continua.

Perfil mediano de cada segmento
 Variable                                             Individual               Zona gris              Distribuidor
 Pedidos                                                              1                      10                        16
 Unidades                                                             2                      17                        39
 Gasto bruto (PKR)                                              2.268                   28.717                   48.767
 Ticket mediano (PKR)                                           1.404                    2.395                    1.280
 Unidades por pedido                                                 1,0                    2,0                      2,3
 Máx. unidades en un pedido                                           1                       4                         8
 SKUs distintos                                                       1                      13                        26
 Categorías                                                           1                       4                         7
 Meses activos                                                        1                       3                         6



  Un detalle contraintuitivo
  El ticket mediano del distribuidor (PKR 1.280) es igual o menor al del individuo (1.404).
  Compran muchas veces cosas pequeñas y variadas; no hacen pedidos grandes. Por eso un criterio
  basado solo en el ticket habría fallado.




<a name="section-4-5"></a>
### 4.5. Decisión para la Zona Gris

La zona gris es el 1,7 % de los clientes, pero concentra el 7,3 % de las líneas válidas y el 7,1 % de las
unidades. Se evaluó cuánto distorsiona el análisis comparando los escenarios con y sin ella (ambos ya
sin distribuidores):



                                                    Página 8 de 35

![](images/pagina-08.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 Segmento                                  % clientes                 % líneas válidas                 % unidades
 Individual                                              96,1                            60,7                       57,6
 Zona gris                                                  1,7                           7,3                        7,1
 Distribuidor probable                                      2,3                          32,0                       35,3


    Los 20 productos más populares coinciden en 20 de 20 con y sin zona gris.
    El *lift* promedio de co-compra entre categorías es 1,03 con zona gris y 0,92 sin ella; los pares
     con lift mayor a 1 son 48 de 105 contra 39.

  Decisión
  La zona gris introduce una distorsión moderada pero no cambia el patrón general. Se conserva y
  queda marcada con la columna zona_gris, para poder probar su efecto más adelante. Se eliminan los
  1.824 distribuidores probables, cuyo detalle se guarda en distribuidores_excluidos.parquet.



Impacto de excluir a los distribuidores
 Indicador                                          Antes                   Después                     Variación
 Transacciones (líneas)                                   582.701                  422.275                     −27,5 %
 Líneas válidas                                           314.565                  213.768                     −32,0 %
 Pedidos válidos                                          206.452                  147.333                     −28,6 %
 Clientes con compra válida                                 79.946                     78.122                   −2,3 %
 Gasto bruto válido (M PKR)                               1.374,9                   1.062,5                    −22,7 %


Se quitó solo el 2,3 % de los clientes, pero casi un tercio del volumen de líneas. Esto muestra cuánto
habrían sesgado el aprendizaje del modelo.



<a name="section-5"></a>
## 5. Tablas base sin distribuidores

Con el dataset ya depurado se retomó el EDA, organizado en tres niveles: línea (df, v), pedido (ped) y
cliente (cli). Quedaron 147.333 pedidos válidos y 78.122 clientes con compra válida (1.323 de ellos
en zona gris).
Resumen por cliente (solo compras válidas)
 Variable                           Promedio          Mediana             P90                   P99         Máximo
 Pedidos                                     1,9                  1                4                  10            157
 Líneas                                      2,7                  1                6                  16            237
 Unidades                                    3,3                  2                7                  20            390
 Gasto bruto (PKR)                        13.601             2.379           29.999             195.851       2.508.684
 Ticket mediano (PKR)                      5.125             1.423           13.613              52.558       1.039.479
 Unidades por pedido                         1,7                  1                3                  7,3            43
 Máx. unidades en un pedido                  2,0                  1                4                   9             48
 SKUs distintos                              2,4                  1                5                  14             52
 Categorías                                  1,5                  1                3                   5             10


                                                   Página 9 de 35

![](images/pagina-09.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 Variable                             Promedio        Mediana             P90              P99            Máximo
 Meses activos                                1,3                1                2                5                14


Predomina un cliente de baja actividad: 1 pedido, 1 línea y PKR 2.379 de gasto bruto (medianas).
Pero las distribuciones tienen mucha asimetría y valores extremos.

  Decisión
  Para describir a los clientes se usan medianas, percentiles y escalas logarítmicas, que representan
  mejor el comportamiento típico que las medias.





<a name="section-6"></a>
## 6. Análisis univariado

Se analizó cada variable por separado: categóricas, numéricas por línea, por pedido, en el tiempo y
por cliente (siempre sin distribuidores).


<a name="section-6-1"></a>
### 6.1. Variables categóricas





                 Figura 4. Estado de la transacción (verde = compra válida), en escala logarítmica.




                                                 Página 10 de 35

![](images/pagina-10.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                       Figura 5. Porcentaje de líneas por categoría de producto.




                          Figura 6. Porcentaje de líneas por método de pago.

 Solo el 50,6 % de las transacciones son compras válidas; el 37,7 % se cancela y el 11,6 % se
  reembolsa.
 El catálogo está concentrado: *Mobiles & Tablets* (21,9 %), *Men's Fashion* (16,8 %) y
  *Women's Fashion* (10,8 %) suman casi la mitad de las líneas.
 El pago contra entrega (`cod`) es el más usado (46,1 %), seguido por payaxis (15,9 %) y
  easypay (15,5 %).


                                           Página 11 de 35

![](images/pagina-11.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




  Decisión
  Se debe entrenar el modelo exclusivamente con compras válidas (es_compra_valida). Incluir
  cancelaciones haría que el modelo aprenda productos que la gente abandona.




<a name="section-6-2"></a>
### 6.2. Variables numéricas por línea

Estadísticas de las compras válidas (PKR)
 Variable                    Media         Mediana          P90            P99           Máximo          Asimetría
 price                         4.513,7          827,5        14.000         55.250          189.691              5,0
 qty_ordered                        1,2             1              2               5               40           10,3
 monto_bruto                   4.970,6            899        14.000         60.000        1.039.479              9,0
 discount_amount                 544,9              0          2.000         7.000              29.025           4,7




                    Figura 7. Precio unitario, en log10(PKR). La línea roja marca la mediana.




                               Figura 8. Monto bruto de la línea, en log10(PKR).




                                                Página 12 de 35

![](images/pagina-12.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                     Figura 9. Descuento (solo líneas con descuento), en log10(PKR).




                Figura 10. Unidades por línea (10 o más agrupado), en escala logarítmica.

 Precio y monto son muy asimétricos (asimetría de 5 y 9): la mediana es PKR 828 y el percentil
  90, PKR 14.000. Conviene usar log(precio) o el precio relativo a la categoría.
 El 89,6 % de las líneas es de una sola unidad. Hay un pico anómalo en 5 unidades (3.391
  líneas contra 1.124 en 4 unidades), que parecen packs.
 El 32,2 % de las líneas tiene descuento, pero discount_amount no es confiable por línea; para
  medir volumen se usa monto_bruto.




                                            Página 13 de 35

![](images/pagina-13.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-6-3"></a>
### 6.3. Variables a nivel pedido





                     Figura 11. Porcentaje de pedidos según número de líneas.




                    Figura 12. Ticket del pedido (`grand_total`), en log10(PKR).




                                         Página 14 de 35

![](images/pagina-14.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                          Figura 13. Porcentaje de pedidos según unidades totales.

 Variable                           Media         Mediana             P90              P99            Máximo
 Líneas por pedido                          1,5              1                3                6                38
 Unidades por pedido                        1,7              1                3                8                48
 grand_total (PKR)                    6.378,4           1.549           16.899           61.813         1.039.479


El pedido típico es pequeño: 1 línea, 1 unidad y un ticket mediano de PKR 1.549. El 90 % de los
pedidos tiene 3 líneas o menos, por lo que la co-compra dentro de un mismo pedido es una señal
escasa para el recomendador.


<a name="section-6-4"></a>
### 6.4. Evolución en el tiempo





                             Figura 14. Líneas por mes: todas frente a válidas.




                                              Página 15 de 35

![](images/pagina-15.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                     Figura 15. Monto bruto mensual de compras válidas (millones de PKR).

Los cuatro meses con más compras válidas
 Mes                            Líneas totales                Líneas válidas             Monto bruto (M PKR)
 2017-11                                       69.209                        37.380                            297,5
 2016-11                                       46.332                        25.038                              48,3
 2018-03                                       36.751                        14.995                            135,7
 2018-02                                       22.134                        11.935                            118,3


El negocio creció y es estacional. Hay picos en noviembre (posiblemente por campañas tipo 11.11 o
Black Friday): de 25.038 líneas válidas en 2016-11 a 37.380 en 2017-11, con un monto bruto unas 6
veces mayor (PKR 298 M contra 48 M). También hay un pico menor en febrero-marzo de 2018.


<a name="section-6-5"></a>
### 6.5. Clientes: recurrencia y variedad





                  Figura 16. Porcentaje de clientes y de gasto según número de pedidos válidos.




                                                 Página 16 de 35

![](images/pagina-16.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                               Figura 17. Gasto bruto por cliente, en log10(PKR).




                        Figura 18. Porcentaje de clientes según SKUs distintos comprados.

Clientes y gasto según pedidos válidos
 Pedidos válidos                     Clientes                      % clientes                % gasto bruto
 1                                              51.662                          66,1                            24,6
 2                                              12.097                          15,5                            12,9
 3                                               5.243                           6,7                            10,8
 4-5                                             5.492                           7,0                            21,1
 6-10                                            2.940                           3,8                            19,5
 11-20                                            610                            0,8                             9,2
 > 20                                              78                            0,1                             1,9


      El 66,1 % de los clientes compró una sola vez y el 44 % compró un único producto en una
       sola unidad: el problema de “cold start” es severo.




                                                 Página 17 de 35

![](images/pagina-17.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



    Esos clientes de un solo pedido son dos tercios de la base pero solo el 24,6 % del gasto. En
     cambio, el 4,7 % con 6 o más pedidos genera el 30,6 %. La recurrencia concentra el valor.


<a name="section-6-6"></a>
### 6.6. Banderas de calidad de datos

 Bandera                                               % de todas las líneas                 % de líneas válidas
 precio_cero                                                                   0,39                                  0,00
 descuento_inconsistente                                                       1,33                                  1,70
 grand_total_negativo                                                          0,01                                  0,00
 qty_atipica                                                                   0,00                                  0,00
 uso_codigo_comision                                                          11,36                                13,78
 cuenta_interna_probable                                                       0,21                                  0,04


Los valores atípicos son poco frecuentes. La bandera relevante es uso_codigo_comision : el 13,8 % de
las líneas válidas pasa por un código de vendedor o afiliado. Las cuentas internas son solo el 0,04 %
de las líneas válidas, pero conviene excluirlas de los rankings de clientes.



<a name="section-7"></a>
## 7. Análisis bivariado

Aquí se cruzaron variables de a pares para entender qué categorías y métodos de pago terminan en
compra, cómo se distribuyen precios, cantidades y descuentos, y cómo influye la estacionalidad.


<a name="section-7-1"></a>
### 7.1. ¿Qué termina en compra válida?





               Figura 19. Destino de la transacción por categoría (%): válida, cancelada, reembolso u otro.




                                                    Página 18 de 35

![](images/pagina-18.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                         Figura 20. Destino de la transacción por método de pago (%).

% de transacciones que terminan en compra válida
 Categoría                          %                      Método de pago                             %
 Books                              71       customercredit                                           82
 Soghaat                            64       cod                                                      70
 Health & Sports                    62       easypay_voucher                                          60
 Beauty & Grooming                  62       jazzvoucher                                              41
 School & Education                 61       jazzwallet                                               40
 Kids & Baby                        60       easypay                                                  29
 Home & Living                      59       payaxis                                                  28
 Women's Fashion                    57       easypay_ma                                               25
 Men's Fashion                      56       bankalfalah                                              23
 Superstore                         55       ublcreditcard                                            21
 Desconocida                        53       apg                                                      18
 Appliances                         47       mygateway                                                 1
 Computing                          44
 Entertainment                      43

 Mobiles & Tablets                  42
 Others                             31



    El método de pago pesa mucho más que la categoría: por categoría la tasa de compra válida
     va del 31 % al 71 %; por método, del 1 % al 82 %.
    Con crédito del cliente (82 %) y contra entrega (70 %, con 20,5 % de reembolsos) casi todo se
     concreta. Con pagos online (apg, ublcreditcard, bankalfalah, easypay, payaxis) solo el 18-29 %,
     y mygateway casi nunca.
    Por categoría concretan más *Books* (71 %) y *Soghaat* (64 %), y menos *Others* (31 %),
     *Mobiles & Tablets* (42 %) y *Entertainment* (43 %).



                                               Página 19 de 35

![](images/pagina-19.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-7-2"></a>
### 7.2. Precio y cantidad por categoría





                    Figura 21. Precio unitario por categoría (PKR, escala logarítmica).




                   Figura 22. Porcentaje de líneas con dos o más unidades, por categoría.

   Categorías caras (precio mediano): *Entertainment* (PKR 18.960), *Mobiles & Tablets*
    (6.999), *Appliances* (3.508) y *Computing* (1.350).
   Categorías baratas: *Soghaat* (220), *School & Education* (300), *Superstore* (349) y
    *Kids & Baby* (350). La categoría ya dice mucho del rango de precio.
   Compra por cantidad: *Others* (71 % de las líneas con 2 o más unidades) y *Superstore*
    (36 %); en el resto, entre 3 % y 16 %.




                                             Página 20 de 35

![](images/pagina-20.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-7-3"></a>
### 7.3. Descuentos y códigos de comisión





           Figura 23. Porcentaje de líneas con descuento por categoría, según uso de código de comisión.




                        Figura 24. Profundidad del descuento (% del bruto) cuando existe.

El descuento es habitual en *Entertainment* (78 % de las líneas), *Appliances* (55 %), *Superstore*
(54 %), *Mobiles* (54 %) y *Computing* (51 %); en el resto no pasa del 24 %. Con código de
comisión el descuento es menos profundo (mediana de 14,5 % del bruto contra 20 %), por lo que no
funciona como un descuento adicional.




                                                 Página 21 de 35

![](images/pagina-21.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-7-4"></a>
### 7.4. Estacionalidad y mezcla de pagos





Figura 25. Estacionalidad por categoría (índice 1 = mes promedio de la categoría). Los tonos más oscuros indican meses
                                          de venta muy superior al promedio.




                      Figura 26. Mezcla de métodos de pago por trimestre (compras válidas, %).

   Hay estacionalidad por categoría, no solo un pico general: noviembre arrastra casi todo (sobre
    todo moda, electrónica y *Soghaat*), *Superstore* tiene ciclo propio (abril y agosto de 2017) y
    *Others* se dispara en febrero y marzo de 2018.
   *Desconocida* se concentra en 2016 (88 % de sus líneas válidas): es un problema de datos de
    esa etapa, no un tipo de producto.
   La mezcla de pagos cambia: cod oscila entre 68 % y 90 % hasta el tercer trimestre de 2017 y
    baja al 46-60 % desde el cuarto trimestre, cuando crecen easypay y easypay_voucher.




                                                   Página 22 de 35

![](images/pagina-22.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-7-5"></a>
### 7.5. Correlaciones a nivel línea





          Figura 27. Correlación de Spearman entre variables numéricas a nivel línea (compras válidas).

   price y monto_bruto casi coinciden (0,98) porque el 90 % de las líneas es de una sola unidad.
   La cantidad se relaciona levemente de forma negativa con el precio (−0,11): lo barato se
    compra en más unidades.
   discount_amount se mueve con pct_desc (0,95) y poco con el precio (0,23): el porcentaje es la
    versión comparable entre productos.




                                                Página 23 de 35

![](images/pagina-23.png)

Readme EDA · Perfiles de cliente y sistema de recomendación





<a name="section-8"></a>
## 8. Análisis multivariado



<a name="section-8-1"></a>
### 8.1. Estructura conjunta de las variables por cliente





          Figura 28. Correlación de Spearman entre las variables por cliente (con transformación logarítmica).

    Las variables de actividad se correlacionan entre sí (SKUs y categorías 0,73; pedidos y meses
     activos 0,71; SKUs y pedidos 0,65): describen un mismo eje de intensidad.
    unidades_por_pedido y max_unidades_pedido son casi redundantes (0,98).
    El ticket mediano no se correlaciona con la actividad (0,10 con pedidos, 0,02 con SKUs,
     −0,05 con categorías): comprar caro y comprar mucho son cosas distintas.
Análisis de componentes principales (PCA): cargas y varianza explicada
 Variable                                                PC1                      PC2                      PC3
 n_pedidos                                                        0,39                     0,32                   −0,23
 gasto_bruto                                                      0,27                     0,49                     0,38
 ticket_mediano                                                   0,07                     0,44                     0,60
 unidades_por_pedido                                              0,28                   −0,49                      0,41
 max_unidades_pedido                                              0,37                   −0,42                      0,31
 skus_distintos                                                   0,48                   −0,11                    −0,09
 n_categorias                                                     0,42                   −0,03                    −0,24
 meses_activos                                                    0,39                     0,18                   −0,34
 % de varianza                                                    47,3                     22,0                     18,9


    PC1 (47 %) representa intensidad y variedad de compra.
    PC2 (22 %) opone valor (gasto, ticket) a cantidad (unidades por pedido).
    PC3 (19 %) captura el tamaño del pedido.


                                                   Página 24 de 35

![](images/pagina-24.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-8-2"></a>
### 8.2. Categoría y método de pago combinados





Figura 29. % de transacciones que terminan en compra válida según categoría y método de pago (celdas con al menos 300
                                                      líneas).

El efecto del método de pago es transversal a las categorías: cod y crédito del cliente concretan bien
en casi todas, mientras que bankalfalah y payaxis concretan poco. La excepción es easypay_voucher,
que funciona bien en electrónica (*Entertainment* 68 %, *Mobiles* 67 %, *Appliances* 63 %), muy
por encima del 28-29 % de easypay y payaxis. Se trata de fricción de pago, no de preferencia.



<a name="section-9"></a>
## 9. Segmentación de clientes por perfil

A partir de los hallazgos se creó la variable categórica `perfil_cliente`, basada en los pedidos válidos
de cada cliente. Se cuentan pedidos (y no SKUs) porque miden recurrencia, que es lo que el negocio
quiere aumentar, y no dependen de cuántos productos entran en un pedido.

 Perfil                                Regla                              Rol para el recomendador
 Bajo perfil                1 pedido válido                 Poco interés directo: no hay recurrencia que fidelizar.
                                                            Target: ya repitieron; son quienes el sistema debe
 Perfil intermedio          2 a 4 pedidos válidos
                                                            empujar.
 Alto perfil                5 o más pedidos válidos         Meta: que los intermedios lleguen aquí.




                                                    Página 25 de 35

![](images/pagina-25.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-9-1"></a>
### 9.1. ¿Tienen sentido los cortes?





        Figura 30. % de clientes según pedidos válidos (gris = bajo; amarillo = intermedio; verde = alto).




                               Figura 31. % del gasto bruto según pedidos válidos.




                                                Página 26 de 35

![](images/pagina-26.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




               Figura 32. Variedad que acompaña a la recurrencia: SKUs y categorías distintas (medianas).

Comportamiento según número de pedidos (10 = 10 o más)
 Pedidos         Clientes       % clientes      % gasto         SKUs           Categ.        Meses              Ticket (PKR)
 1                   51.662              66,1           24,6            1              1                 1                 1.299
 2                   12.097              15,5           12,9            2              2                 1                 1.583
 3                    5.243               6,7           10,8            3              2                 2                 1.499
 4                    3.918               5,0           15,9            4              2                 1                 3.504
 5                    1.574               2,0            5,2            6              3                 3                 1.419
 6                     999                1,3            4,8            7              3                 3                 1.689
 7                     740                0,9            4,7            7              3                 3                 1.771
 8                     612                0,8            5,4            7              3                 3                 3.030
 9                     388                0,5            2,6           10              4                 4                 1.550
 10+                   889                1,1           13,1           10              3                 4                 3.554


      Pasar de 4 a 5 pedidos coincide con un salto de variedad: la mediana de SKUs sube de 4 a 6, la
       de categorías de 2 a 3 y la de meses activos de 1 a 3.
      Entre 1 y 2 pedidos también cambia el tipo de cliente: quien repite ya tiene 2 SKUs y 2
       categorías (contra 1 y 1).
      La base está muy desbalanceada: el 66 % tiene 1 pedido y solo el 6,7 % llega a 5 o más.


<a name="section-9-2"></a>
### 9.2. Resultado de la segmentación

                                                             %                             Pedidos           Gasto      SKUs
 Perfil                       Clientes     % clientes                       % gasto
                                                           pedidos                         (med.)            (med.)     (med.)
 Bajo perfil                     51.662          66,1           35,1            24,6                 1          1.400            1
 Perfil intermedio               21.258          27,2           37,7            39,5                 2          5.492            3
 Alto perfil                      5.202           6,7           27,2            35,9                 7         23.850            7




                                                        Página 27 de 35

![](images/pagina-27.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                     Figura 33. Mezcla de categorías por perfil de cliente (% de líneas).




                                  Figura 34. PCA de los clientes por perfil.

 Bajo perfil: 51.662 clientes (66,1 %) con solo el 24,6 % del gasto.
 Perfil intermedio (target): 21.258 clientes (27,2 %) con el 39,5 % del gasto y el 37,7 % de los
  pedidos. Es el grupo que más gasta en total y el de mayor margen de crecimiento.
 Alto perfil (meta): 5.202 clientes (6,7 %) con el 35,9 % del gasto. Gastan 4,3 veces más que un
  intermedio (mediana de PKR 23.850 contra 5.492), con 7 pedidos contra 2 y 7 SKUs contra 3.
 El ticket mediano es casi el mismo (PKR 1.717 contra 1.738): el alto perfil gasta más porque
  compra más veces, no porque compre más caro.
 Categorías: el alto perfil sobrerrepresenta *Superstore*, *Soghaat* y *Entertainment* (aprox.
  7-8 % de sus líneas contra 3-4 % en bajo perfil). *Men's Fashion* concentra la compra única
  (23 % de las líneas del bajo perfil contra 14 % del alto).
 PCA: los perfiles forman un continuo con superposición, no clusters naturales.

Decisión y advertencia
Los cortes 1 / 2-4 / 5+ tienen respaldo empírico, pero son una decisión de negocio, razonable aunque
no natural. El objetivo del recomendador es generar más pedidos, no pedidos más caros.




                                              Página 28 de 35

![](images/pagina-28.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-9-3"></a>
### 9.3. ¿Cuántos intermedios llegan a alto perfil sin recomendador?

Para saber qué mejora podría atribuirse al recomendador, primero hay que medir qué ocurre solo. Se
fijó un corte al 28 de febrero de 2018 y se observó el resultado unos 6 meses después (hasta el 28 de
agosto de 2018).
Perfil al final según perfil al corte (%)
 Perfil al corte                            Bajo perfil                 Intermedio                  Alto perfil
 Bajo perfil                                               96,4                         3,4                         0,2
 Perfil intermedio                                          0,0                        96,1                         3,9
 Alto perfil                                                0,0                         0,0                       100,0


De 17.124 intermedios al corte, solo 668 (3,9 %) llegaron a alto perfil. Esa es la línea de base
natural contra la que se medirá al recomendador.
Conversión a alto perfil según recencia (días desde la última compra al corte)
 Recencia                                    Clientes                   Convierten                   Tasa (%)
 ≤ 30 días                                                1.575                        240                         15,2
 31-90 días                                               1.622                        116                          7,2
 91-180 días                                              5.054                        201                          4,0
 > 180 días                                               8.873                        111                          1,3


Qué distingue a quienes convierten (medianas al corte)
 Variable                                                   No convierte                         Convierte
 Pedidos                                                                          2                                   4
 Gasto bruto (PKR)                                                          4.598,5                             22.220
 Recencia (días)                                                                199                                81,5
 Antigüedad (días)                                                              333                                119
 % pago contra entrega                                                        100,0                                16,7
 SKUs / categorías / unidades por pedido                                 3 / 2 / 1,2                         3 / 2 / 1,2


    La conversión sube con la cercanía a la meta: 1,4 % con 2 pedidos, 4,5 % con 3 y 11 % con 4.
    La recencia es la señal más fuerte: convierte el 15,2 % de quienes compraron en los últimos
     30 días y solo el 1,3 % de quienes llevan más de 180 días sin comprar, que son más de la mitad
     de los intermedios (8.873 de 17.124).
    Quienes convierten ya gastaban más, son más nuevos y pagan menos contra entrega. Es en
     buena parte un efecto cohorte (clientes captados cuando el pago online pesaba más y que
     siguen activos), no una relación causal.
    La variedad ayuda poco por sí sola: 3,1 % de conversión con 2 SKUs distintos contra 5,9 % con
     5 o más.




                                               Página 29 de 35

![](images/pagina-29.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




  Implicancia
  El recomendador rinde sobre clientes activos. A los intermedios dormidos (más de 180 días) les
  corresponde una acción de reactivación, no una recomendación de producto.





<a name="section-10"></a>
## 10. Variables derivadas para el recomendador

Se construyeron tres tablas, una por entidad, todas sin distribuidores:

 Tabla                                    Grano                                  Para qué sirve
 interacciones                  Cliente × SKU              Feedback implícito para filtrado colaborativo
 items_features                 SKU                        Contenido, popularidad, calidad y vigencia
 clientes_features              Cliente                    Perfil, RFM, perfil_cliente y *cold start*




<a name="section-10-1"></a>
### 10.1. Decisiones de diseño

 Decisión                                                                        Motivo
 Feedback implícito (el cliente compró)           No hay calificaciones explícitas; la compra es la señal disponible.
 feedback_implicito = log1p(unidades)             Amortigua las compras de varias unidades para que no dominen.
 recompra (más de un pedido del mismo SKU)        Marca la repetición, distinta del descubrimiento.
                                                  Da más peso a lo reciente (vida media de 90 días). La fecha de
 peso_temporal = exp(−días / 90)
                                                  referencia es el día siguiente a la última compra del dataset.
 Tasas de cancelación y reembolso suavizadas      Usan todas las transacciones; el suavizado evita tasas extremas en
 (prior bayesiano, a = 10)                        productos con pocas ventas.
 pedidos_para_alto_perfil                         Mide la distancia de cada cliente a la meta (5 pedidos).




<a name="section-10-2"></a>
### 10.2. Interacciones cliente × SKU

Las 213.768 líneas válidas se resumen en 190.129 pares cliente × SKU. La recompra del mismo
SKU es baja (7,2 %) y crece con el perfil: 9,9 % en intermedios y 15,1 % en alto perfil (0 % en bajo
perfil, por definición). Predomina el descubrimiento sobre la repetición.


<a name="section-10-3"></a>
### 10.3. Variables de producto

El catálogo es efímero y de cola muy larga:

 Indicador del catálogo                                                                           Valor
 SKUs totales                                                                                    53.638
 SKUs "fríos" (menos de 5 compradores)                                                           86,7 %
 SKUs con ventas en los últimos 90 días                                                          12,6 %
 Vida mediana de un SKU                                                                           0 días
 SKUs vendidos en un solo día                                                                    59,9 %




                                                   Página 30 de 35

![](images/pagina-30.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




  Decisiones derivadas
  (a) El filtrado colaborativo puro sobre SKUs será frágil. (b) Hay que recomendar solo ítems activos
  (activo_90d). (c) Conviene apoyarse en atributos que generalizan: categoría, nivel de precio y
  popularidad reciente.




<a name="section-10-4"></a>
### 10.4. Variables de cliente

Se generaron 47 columnas por cliente (16 son share_cat_*, el perfil de categorías), que incluyen RFM
(recencia, frecuencia y monto en quintiles), antigüedad, categoría favorita, concentración y entropía
de categorías, canal de pago y fricción. El nivel de historial de SKUs permite elegir estrategia según
cuánto se conoce al cliente:

 Perfil                                      Frío (1 SKU)               Tibio (2-4)                Cálido (5+)
 Bajo perfil                                             39.559                    10.770                        1.333
 Perfil intermedio                                        3.428                    13.257                        4.573
 Alto perfil                                                104                       1.135                      3.963


El 23 % de los clientes de bajo perfil compró 2 o más SKUs en su único pedido, así que aportan
señal de co-compra aunque no repitan. Entre los intermedios, 3.428 (16 %) siguen fríos y 4.573
(22 %) ya son cálidos. La idea es usar popularidad y contenido para los fríos y filtrado
colaborativo para los cálidos.


<a name="section-10-5"></a>
### 10.5. Dispersión, cola larga y arranque en frío





           Figura 35. Cola larga: % acumulado de interacciones frente a % de SKUs (más populares primero).




                                                  Página 31 de 35

![](images/pagina-31.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




                              Figura 36. Cantidad de clientes distintos por SKU, en log10.

   La matriz cliente × SKU es extremadamente rala (78.122 × 53.638; densidad de 0,0045 %). A
    nivel categoría sube al 9,1 %.
   El 59,5 % de los SKUs tiene un único comprador. Solo 3.101 SKUs (5,8 %) cubren la mitad de
    las interacciones y se necesitan 18.671 (34,8 %) para cubrir el 80 %.
   Solo el 44,8 % de los clientes compró 2 o más SKUs distintos y apenas el 12,6 % compró 5 o
    más: un modelo del tipo "quien compró A compró B" tiene señal para menos de la mitad de la
    base.


<a name="section-10-6"></a>
### 10.6. Co-compra entre categorías (lift)





Figura 37. Lift de co-compra entre categorías, sin distribuidores. Valores mayores a 1 indican que se compran juntas más
                                                 de lo esperado por azar.

Par de categorías                                                                                  Lift
Books – School & Education                                                                         5,5


                                                   Página 32 de 35

![](images/pagina-32.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 Par de categorías                                                                          Lift
 Soghaat – Superstore                                                                       3,0
 Kids & Baby – School & Education                                                           2,6
 Home & Living – Kids & Baby                                                                2,2
 Home & Living – Superstore                                                                 2,0
 Beauty & Grooming – Superstore                                                             1,9


Sin distribuidores, las co-compras son selectivas (lift promedio de 1,03): hay pocas asociaciones
fuertes, pero con sentido comercial. *Others* está aislada (lift promedio de 0,36 con el resto): quien
compra ahí compra solo ahí.


<a name="section-10-7"></a>
### 10.7. Archivos generados

El notebook cierra con validaciones automáticas: que el cruce de tablas no cambie la cantidad de filas,
que las claves sean únicas, que el perfil sea coherente con los pedidos, que no queden valores nulos en
las variables numéricas y que ningún distribuidor haya quedado en las tablas finales.

 Archivo                                                       Contenido                            Tamaño
 transacciones_sin_distribuidores.parquet     Transacciones + variables de cliente                  23,7 MB
 clientes_features.parquet                    Variables por cliente (47 columnas)                   2,3 MB
 items_features.parquet                       Variables por SKU                                     2,0 MB
 interacciones.parquet                        Pares cliente × SKU                                   3,4 MB
 distribuidores_excluidos.parquet             Detalle de los 1.824 distribuidores                   0,1 MB





<a name="section-11"></a>
## 11. Conclusiones y próximos pasos



<a name="section-11-1"></a>
### 11.1. Hallazgos clave

  1. Datos coherentes: el archivo cumple las validaciones del ETL. Solo el 50,6 % de las
     transacciones son compras válidas, y esa es la base correcta para el recomendador.
  2. Distribuidores excluidos: 1.824 clientes (2,3 %) concentraban el 32 % de las líneas válidas y
     el 22,7 % del gasto. La zona gris se mantiene, marcada con zona_gris.
  3. Base limpia: 78.122 clientes y 147.333 pedidos válidos. El 66,1 % compró una sola vez y el
     44 % compró un único producto en una sola unidad.
  4. Perfiles: 66,1 % bajo perfil, 27,2 % intermedio y 6,7 % alto. El intermedio genera el 39,5 % del
     gasto. El alto perfil gasta 4,3 veces más con el mismo ticket: la diferencia es la frecuencia.
  5. Conversión natural baja y dependiente de la recencia: solo el 3,9 % de los intermedios llegó
     a alto perfil en ~6 meses; sube al 11 % con 4 pedidos y al 15,2 % si compraron en los últimos
     30 días, y cae al 1,3 % si llevan más de 180 días sin comprar.
  6. Catálogo efímero: el 59,9 % de los SKUs se vende en un solo día, el 86,7 % tiene menos de 5
     compradores y solo el 12,6 % está activo. La densidad cliente × SKU es de 0,0045 %.
  7. Estacionalidad por categoría y cambio en los medios de pago: el método de pago explica
     gran parte de la cancelación.

                                             Página 33 de 35

![](images/pagina-33.png)

Readme EDA · Perfiles de cliente y sistema de recomendación




<a name="section-11-2"></a>
### 11.2. Decisiones para el modelado

     Entrenar con transacciones_sin_distribuidores. Población objetivo: clientes de perfil intermedio.
      Métrica de negocio: conversión a alto perfil frente a la línea de base de 3,9 %.
     Sugerir al equipo de marketing que recomiende durante los primeros 30 días posteriores a la
      última compra. Si un cliente intermedio superó los 6 meses sin comprar, desarrollar estrategias
      de reactivación.
     Los clientes de bajo perfil no son el objetivo, pero aportan señal de popularidad y co-compra.
      Los clientes nuevos (58 % de los pares del conjunto de prueba, según el notebook) se atienden
      con una línea base de popularidad por categoría.
     Recomendar solo ítems activos y apoyarse en categoría, nivel de precio y popularidad reciente
      para manejar el catálogo efímero.


<a name="section-11-3"></a>
### 11.3. Registro de decisiones

#                             Decisión                                                 Motivo principal
                                                                 Evitar que el modelo aprenda productos abandonados
    1   Trabajar solo con compras válidas
                                                                 (cancelaciones y reembolsos).
        Excluir distribuidores probables (3+ señales o           Compran con otra lógica y distorsionaban volumen,
    2
        pedido de 50+ unidades)                                  popularidad y co-compra.
                                                                 Distorsión moderada; excluirla sería más agresivo de lo que
    3   Mantener la zona gris (marcada con zona_gris)
                                                                 la evidencia respalda.
    4   Usar medianas, percentiles y escalas logarítmicas        Distribuciones muy asimétricas con valores extremos.
        Medir el ticket por pedido (grand_total una vez por
    5                                                            Evitar inflar el ticket al sumar por línea.
        increment_id)
                                                                 Mide recurrencia, el objetivo del negocio; los cortes tienen
    6   Segmentar por pedidos válidos: 1 / 2-4 / 5+
                                                                 respaldo empírico.
                                                                 No es confiable por línea; el código de comisión es
    7   No usar discount_amount como señal de preferencia
                                                                 contexto promocional.
    8   Variables de pago robustas al cambio de mezcla           La proporción de cod cambió fuertemente desde 2017-T4.
        Feedback implícito con log1p(unidades) y peso
    9                                                            Amortiguar compras múltiples y priorizar lo reciente.
        temporal (90 días)
        Suavizado bayesiano en tasas de cancelación y
 10                                                              Evitar tasas extremas en SKUs con pocas ventas.
        reembolso
 11     Recomendar solo ítems activos (últimos 90 días)          Solo el 12,6 % del catálogo tiene ventas recientes.
 12     Excluir cuentas internas de los rankings de clientes     Son cuentas de la tienda, no clientes reales.




<a name="section-11-4"></a>
### 11.4. Riesgos y pendientes

     La detección de distribuidores es una regla con umbrales (percentil 97 y 50 unidades).
      Conviene validar una muestra con el negocio. La zona gris se parece a los distribuidores en
      algunos aspectos.
     A futuro, convendría estructurar la base del negocio en un Data Warehouse que separe bien las
      transacciones de clientes individuales y de distribuidores.
     Los perfiles son un continuo: los cortes 1 / 2-4 / 5+ son una decisión de negocio.




                                                         Página 34 de 35

![](images/pagina-34.png)

Readme EDA · Perfiles de cliente y sistema de recomendación



 La conversión histórica del 3,9 % es una referencia, no un efecto causal: parte se explica
  por un efecto cohorte.
 `Desconocida` (88 % en 2016) es deuda de calidad de datos. Además, sin atributos de
  producto (nombre, marca, descripción) el sku es un código opaco; conseguirlos mejoraría el
  manejo de ítems fríos.




                                        Página 35 de 35

![](images/pagina-35.png)

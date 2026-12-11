# Modelado: sistema de recomendación

Cómo funciona el recomendador, cómo ejecutarlo y qué resultados dio. El análisis está en [`notebooks/03_modelado.ipynb`](../notebooks/03_modelado.ipynb), y el modelo, como código reutilizable, en [`src/recomendador.py`](../src/recomendador.py) (ver [El módulo `src/recomendador.py`](#el-módulo-srcrecomendadorpy)).

**Objetivo:** que más clientes de **perfil intermedio** (2 a 4 pedidos) pasen a **alto perfil** (5 o más) comprando con más frecuencia. El recomendador les sugiere 10 productos que probablemente compren, para generar más pedidos.

## Cómo ejecutarlo

1. Instala el entorno siguiendo la [guía de ejecución](guia_ejecucion.md). El modelado usa `scikit-learn` y `scipy`, que ya están en `requirements.txt`.
2. Corre `01_ETL.ipynb` y `02_EDA.ipynb`. El EDA genera `transacciones_sin_distribuidores.parquet`, que es la entrada del modelado.
3. El notebook lo lee desde esta ruta:
   ```
   data/processed/transacciones_sin_distribuidores.parquet
   ```
   Si el archivo quedó en otra carpeta (la raíz del repo o `notebooks/`), muévelo ahí.
4. Abre `notebooks/03_modelado.ipynb`, elige como kernel el Python del entorno `PyAppy/` y ejecútalo de principio a fin. Tarda menos de un minuto.

También se puede ejecutar desde la terminal, con el entorno activado:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/03_modelado.ipynb
```

## El módulo `src/recomendador.py`

Es el modelo del notebook pasado a un módulo, para entrenarlo desde un script (`src/entrenar.py`) y usarlo en la app sin depender del notebook. Da los mismos resultados (Hit@10 del modelo final: 7,54 %).

La clase principal es `Recomendador`, con la interfaz de scikit-learn (`fit` y parámetros en el constructor):

| Parámetro | Valor por defecto | Qué controla |
|---|---|---|
| `k` | 10 | Largo de la lista de recomendaciones. |
| `alfa` | 0,5 | Peso del colaborativo frente al contenido en el híbrido. |
| `beta` | 0,5 | Peso del híbrido frente a la popularidad por categoría en el modelo final. |
| `min_compradores_cf` | 5 | El colaborativo solo opina sobre productos con al menos estos compradores. |
| `dias_activo` | 90 | Un producto es recomendable si tuvo ventas en estos días previos al corte. |

Para pedir recomendaciones a partir del modelo ya entrenado (lo guarda `src/entrenar.py` en `models/recomendador.pkl`), desde la raíz del repo:

```python
import pickle

with open("models/recomendador.pkl", "rb") as archivo:
    recomendador = pickle.load(archivo)

recomendador.historial(cliente)                       # lo que el cliente compró antes del corte
recomendador.recomendar(cliente)                      # top 10 del modelo final, con su puntaje
recomendador.recomendar(cliente, modelo="Colaborativo", k=5)
```

`cliente` es el id del cliente (columna `customer_id`). Los nombres de los modelos están en la lista `MODELOS` del módulo (`from src.recomendador import MODELOS`). Si un cliente tiene pocos candidatos posibles, la lista puede salir más corta que `k`: nunca se rellena con productos inactivos o ya comprados.

El módulo también tiene las funciones del resto del proceso: `cargar_datos`, `fecha_corte`, `particionar` (separación por fecha sin fuga de información), `evaluar` (métricas por modelo), `ic_hit` (intervalo de confianza por bootstrap) y `hit_por_recencia`.

Los tests están en `tests/test_recomendador.py`: casos borde con datos de juguete (que no se use información posterior al corte, empates, listas cortas, parámetros inválidos, ids como texto) y un test de regresión con el dataset real que exige el Hit@10 de 7,54 %. Cómo correrlos: ver la [guía de ejecución](guia_ejecucion.md#tests).

## Cómo funciona

### Datos y separación por fecha

- **Corte temporal 80/20:** los modelos aprenden de las compras anteriores al 27/02/2018 (80 % más antiguo) y se evalúan con lo que los intermedios compraron después (20 % más reciente).
- **Perfil al momento del corte:** el transformador `FeatureEngineeringClientes` calcula el perfil y la recencia de cada cliente solo con pedidos anteriores al corte. No se usa `perfil_cliente` del EDA porque está calculado con todo el período, y eso sería usar información del futuro.
- **Quién entrena y quién se evalúa:** entrenan los clientes de perfil intermedio y alto (20.868 clientes). Se evalúa sobre los intermedios que volvieron a comprar productos nuevos después del corte (1.566 clientes).
- **Productos:** las variantes de un mismo producto (talles, recargas) se unifican. Quedan 27.814 productos, de los cuales 5.578 (20,1 %) tuvieron ventas en los 90 días previos al corte (`activo_90d`).

### Modelos comparados

| Modelo | Cómo decide qué recomendar |
|---|---|
| Popularidad 90 días | Lo más vendido de los últimos 90 días, igual para todos. Es la referencia mínima. |
| Popularidad por categoría | Lo más vendido de los últimos 90 días, ponderado por las categorías que compra cada cliente. |
| Colaborativo | "Quien compró A también compró B": similitud coseno entre productos según qué clientes los compraron. Solo opina sobre productos con 5 o más compradores. |
| Contenido | Productos parecidos a los que el cliente ya compró, según marca, palabras del nombre, categoría y rango de precio (TF-IDF). Sirve para productos con pocas ventas. |
| Híbrido | `α · colaborativo + (1 − α) · contenido`, con α = 0,5. |
| **Híbrido + popularidad** | `β · híbrido + (1 − β) · popularidad por categoría`, con β = 0,5. **Es el modelo final.** |

### Lista de recomendaciones

Cada modelo puntúa todos los productos y recomienda los **10 de mayor puntaje**, con dos reglas:

- **Solo productos activos** (con ventas en los 90 días previos). El catálogo es efímero: recomendar algo que ya no se vende es un acierto imposible.
- **No se repite lo que el cliente ya compró.**

## Cómo se evalúa

Se compara la lista de 10 recomendaciones con lo que cada cliente compró después del corte. Cuenta todo lo que compró, aunque no esté en el catálogo activo (no poder recomendarlo también es un fallo).

| Métrica | Qué mide |
|---|---|
| **Hit@10** | % de clientes con al menos un acierto en su lista. Es la métrica principal: cada acierto es un pedido más. Se informa con su intervalo de confianza del 95 % (bootstrap). |
| **NDCG@10** | Como Hit/Recall, pero premia que el acierto aparezca arriba en la lista (importa en mails o banners con pocos lugares). |
| Precision@10 | De los 10 recomendados, % que el cliente compró después. Tiene techo bajo: si compró 1 producto nuevo, el máximo es 10 %. |
| Recall@10 | De lo que compró después, % que estaba en la lista. |
| Cobertura | % del catálogo activo que aparece en alguna lista: ¿personaliza o recomienda lo mismo a todos? |
| Novedad | % de recomendados de marcas que el cliente nunca compró: ¿descubre o se queda en la burbuja? |

## Resultados

**Línea de base del negocio (sin recomendador):** de los 16.916 clientes intermedios al corte, el **9,4 %** volvió a comprar en los 6 meses siguientes y el **4,0 %** llegó a alto perfil.

Resultados sobre 1.566 clientes evaluados (todas las métricas en %; NDCG multiplicado por 100):

| Modelo | Hit@10 | IC 95 % | NDCG@10 | Precision@10 | Recall@10 | Cobertura | Novedad |
|---|---|---|---|---|---|---|---|
| Popularidad 90 días | 0,9 | 0,4 – 1,3 | 0,33 | 0,09 | 0,7 | 0,2 | 98,2 |
| Popularidad por categoría | 6,6 | 5,6 – 7,9 | 2,28 | 0,72 | 4,6 | 3,2 | 89,7 |
| Colaborativo | 5,9 | 4,7 – 7,0 | 2,04 | 0,63 | 3,4 | 14,5 | 82,0 |
| Contenido | 4,3 | 3,3 – 5,3 | 1,54 | 0,45 | 2,5 | 46,9 | 37,2 |
| Híbrido | 5,8 | 4,6 – 6,9 | 2,13 | 0,63 | 3,3 | 43,9 | 41,6 |
| **Híbrido + popularidad** | **7,5** | **6,3 – 8,8** | **2,84** | **0,82** | **4,9** | **32,5** | **58,9** |

### Hallazgos

1. **El mejor modelo es el híbrido + popularidad.** Acierta al menos un producto al 7,5 % de los clientes y tiene el mejor NDCG, o sea que además ubica los aciertos más arriba. En una comparación pareada por cliente le gana al híbrido solo por +1,8 puntos (IC 95 %: +1,0 a +2,7) y a la popularidad por categoría por +0,9 (IC 95 %: +0,1 a +1,7, apenas significativo).
2. **Recomendar solo productos activos fue el cambio de mayor impacto:** el Hit@10 del híbrido pasó de 4,6 % a 5,8 % con el mismo modelo.
3. **La popularidad reciente por categoría es un rival fuerte**, pero recomienda casi lo mismo a todos (3 % del catálogo). El modelo final cubre el 32 % y el 59 % de sus recomendaciones son de marcas nuevas para el cliente: personaliza más y acierta más.
4. **La popularidad global casi no acierta (0,9 %):** los intermedios no compran "lo más vendido".
5. **El contenido solo se queda en la burbuja:** 37 % de novedad, casi siempre recomienda marcas que el cliente ya compró.
6. **Precision@10 queda por debajo del 1 % en todos los modelos** por su techo: la mayoría compró 1 o 2 productos nuevos. Para comparar sirven más Hit@10 y NDCG@10.

### La recencia es lo que más importa

Hit@10 (%) según los días desde la última compra al momento del corte:

| Recencia | Clientes | Popularidad por categoría | Híbrido | Híbrido + popularidad |
|---|---|---|---|---|
| ≤ 30 días | 375 | 12,8 | 13,1 | **13,6** |
| 31 a 90 días | 289 | 3,8 | 5,5 | 5,5 |
| 91 a 180 días | 473 | 6,6 | 4,0 | 7,8 |
| > 180 días | 429 | 3,3 | 1,4 | **3,3** |

El modelo final acierta **4 veces más** con quienes compraron en los últimos 30 días que con quienes llevan más de 6 meses sin comprar. Coincide con el EDA, donde la recencia era la señal más fuerte de conversión.

**Recomendación para el negocio:** enviar las recomendaciones dentro de los 30 días posteriores a cada compra. A los clientes dormidos (más de 6 meses) les corresponde una campaña de reactivación.

### Variables del EDA probadas y descartadas

Probado aparte, con el mismo corte y los mismos clientes (cambio en el Hit@10 del híbrido sobre catálogo activo):

| Variable | Cómo se usó | Resultado |
|---|---|---|
| `activo_90d` | Recomendar solo productos con ventas en los 90 días previos | **+1,2 puntos: se usa** |
| Perfil de categorías (`share_cat_*`) y popularidad 90 días | Popularidad por categoría y modelo final | **Se usa** |
| Recencia al corte | Análisis de resultados por tramo | **Se usa** |
| `peso_temporal` × `log1p(unidades)` | Ponderar la matriz cliente × producto y el perfil de contenido | −0,4 puntos: no se usa |
| Tasa de concreción suavizada (cancelaciones y reembolsos) | Multiplicar el puntaje por la probabilidad de que el producto termine en compra válida | −0,8 puntos: no se usa |
| Clientes de bajo perfil en el entrenamiento | Sumar sus compras a la matriz cliente × producto | −0,4 puntos: siguen fuera |

## Limitaciones y próximos pasos

- **Todo se midió con datos históricos.** Ningún cliente vio las recomendaciones: se mide si coincidían con lo que compraron igual. Sirve para comparar modelos, no para medir cuántos pedidos más genera el recomendador.
- **Próximo paso: un test A/B.** Mostrar recomendaciones a la mitad de los intermedios y comparar con la otra mitad la recompra (hoy 9,4 %) y el paso a alto perfil (hoy 4,0 %).
- **Los pesos α y β no están optimizados.** Con un corte de validación anterior (60 % de los datos), β = 0,25 rindió algo mejor que 0,5. Lo robusto es combinar personalización y popularidad reciente, no el valor exacto del peso.
- **Los productos son códigos opacos.** Con nombre, marca y descripción reales, el modelo de contenido mejoraría, sobre todo para productos nuevos.

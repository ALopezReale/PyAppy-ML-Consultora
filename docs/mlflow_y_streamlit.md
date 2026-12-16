# MLflow y Streamlit: pipeline reproducible y prueba con clientes nuevos

Cómo se entrena, valida y registra el recomendador, y cómo probarlo con clientes nuevos. El código está en [`src/entrenar.py`](../src/entrenar.py) (pipeline) y [`src/recomendador.py`](../src/recomendador.py) (modelo), más la página de Streamlit [`app/pages/cliente_nuevo.py`](../app/pages/cliente_nuevo.py) para probar con clientes nuevos.

## Qué es y para qué sirve

- **Pipeline reproducible:** un solo comando va de los datos al modelo entrenado y sus métricas. Con los mismos datos y el mismo código, cualquiera del equipo obtiene los mismos números.
- **MLflow:** registra cada ejecución: los parámetros que se probaron (α, β, k, fechas de corte), las métricas que dio cada prueba y los archivos que generó (el modelo entrenado y las tablas de resultados). Sirve para comparar corridas, justificar la elección del modelo y volver atrás si algo se rompe.

## Cómo ejecutarlo

Desde la raíz del repo, con el entorno activado (`PyAppy/`):

```bash
pip install -r requirements.txt
python -m src.entrenar
```

Tarda unos 3 minutos. Genera:

| Archivo | Contenido | ¿Se sube a Git? |
|---|---|---|
| `mlflow.db`, `mlruns/` | Registro de MLflow | No (se regenera) |
| `models/recomendador.pkl` | Modelo entrenado que usa la app | No (se regenera) |
| `reports/*.csv`, `reports/linea_base.json` | Tablas de resultados que usa la app | No (se regenera) |

Para ver las corridas en el navegador:

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

y abrir http://127.0.0.1:5000. Arriba a la izquierda, elegir **Model training** (la vista GenAI es para otro tipo de proyectos).

## Qué hace el pipeline, paso a paso

1. **Cortes en el tiempo.** Se ordenan las compras válidas por fecha y se definen dos cortes por cantidad de compras:
   - corte de validación (60 %): 20/11/2017
   - corte de test (80 %): 27/02/2018
2. **Validación: elegir α y β.** Se entrena con lo anterior al 60 % y se prueban 25 combinaciones (α y β en 0 / 0,25 / 0,5 / 0,75 / 1) con lo que pasó entre el 60 % y el 80 %. Lo posterior al 80 % no se mira.
3. **Test: medir una sola vez.** Con los pesos elegidos se entrena con lo anterior al 80 % y se evalúan los 6 modelos con lo que compraron los intermedios después (1.566 clientes evaluables).
4. **Comparación pareada.** El modelo final se compara contra cada uno de los otros cliente por cliente: diferencia de Hit@10 con intervalo de confianza del 95 % (bootstrap).
5. **Clientes nuevos.** Se prueba el modelo con clientes cuya primera compra fue después del corte (el modelo nunca los vio): se le da solo su primer pedido y se mira si acierta lo que compraron después.
6. **Registro.** Todo queda en MLflow y en `reports/`.

### Qué son α y β

El modelo final mezcla tres fuentes de información. α y β son los pesos de esa mezcla (van de 0 a 1):

```
Híbrido = α · Colaborativo + (1 − α) · Contenido
Final   = β · Híbrido      + (1 − β) · Popularidad por categoría
```

- **Colaborativo:** "quien compró A también compró B".
- **Contenido:** productos parecidos por marca, categoría y precio.
- **Popularidad por categoría:** lo más vendido de los últimos 90 días en las categorías que compra el cliente.

Con α = 1 el híbrido es solo colaborativo; con α = 0, solo contenido. Con β = 1 el modelo final es solo personalizado; con β = 0, solo lo más vendido.

## Plan de validación

| Decisión | Criterio |
|---|---|
| División de los datos | Temporal (no aleatoria): se entrena con el pasado y se evalúa con el futuro, como en la realidad |
| Quién se evalúa | Clientes de perfil intermedio al corte (2 a 4 pedidos) que compraron productos nuevos después |
| Métrica principal | **Hit@10**: % de clientes con al menos un acierto en su lista de 10. Cada acierto es un pedido potencial |
| Métricas de apoyo | NDCG@10 (posición del acierto), Precision@10, Recall@10, cobertura del catálogo y novedad de marcas |
| Incertidumbre | Intervalo de confianza del 95 % por bootstrap sobre clientes |
| Elección de α y β | Se quedan los pesos iguales (0,5 y 0,5) **salvo que otra combinación les gane en validación de forma clara** (IC 95 % de la diferencia por encima de 0). Si no, la diferencia es ruido |
| Comparación de modelos | Pareada, cliente por cliente, contra el modelo final |
| Datos nuevos | Clientes que compraron por primera vez después del corte |

**Resultado de la validación:** la mejor combinación fue α = 1 y β = 0,25, con +1,1 puntos de Hit@10 sobre los pesos iguales, pero con un IC 95 % de 0,0 a 2,0: no es una diferencia clara, así que se mantienen α = β = 0,5. Como control, esa combinación en el test daba 6,9 % contra 7,5 % de los pesos iguales: ajustar fino habría empeorado el modelo.

## Resultados

### Test (clientes intermedios del dataset)

| Modelo | Hit@10 | IC 95 % |
|---|---|---|
| **Híbrido + popularidad** | **7,5 %** | 6,3 – 8,8 |
| Popularidad por categoría | 6,6 % | 5,6 – 7,9 |
| Colaborativo | 5,9 % | 4,7 – 7,0 |
| Híbrido | 5,7 % | 4,6 – 6,9 |
| Contenido | 4,2 % | 3,3 – 5,2 |
| Popularidad 90 días | 0,9 % | 0,4 – 1,3 |

En la comparación pareada, el modelo final le gana de forma significativa a los otros cinco (por ejemplo, +0,9 puntos a la popularidad por categoría, IC 95 %: +0,1 a +1,7).

### Clientes nuevos (datos que el modelo nunca vio)

907 clientes cuya primera compra fue después del corte y que volvieron a comprar. Con solo su primer pedido:

| Modelo | Hit@10 | IC 95 % |
|---|---|---|
| **Híbrido + popularidad** | **21,1 %** | 18,5 – 23,7 |
| Híbrido | 20,8 % | 18,3 – 23,5 |
| Colaborativo | 16,4 % | 13,9 – 18,7 |
| Contenido | 12,5 % | 10,5 – 14,7 |
| Popularidad por categoría | 12,0 % | 10,0 – 14,3 |
| Popularidad 90 días | 1,5 % | 0,8 – 2,4 |

Dos aclaraciones para leer este número:
- **No se compara directo con el 7,5 %:** acá son clientes que sí volvieron a comprar, en un período más corto.
- **Muchos aciertos son productos muy parecidos al primero** (alrededor de 7 de cada 10 son de la misma marca y categoría, por ejemplo otro celular de la misma marca).

## Qué queda registrado en MLflow

Experimento `recomendador-pyappy`. Cada ejecución crea una corrida principal (`pipeline completo`) con 37 corridas anidadas:

| Corridas | Etiqueta `etapa` | Qué registran |
|---|---|---|
| 25 `validacion α=… β=…` | `validacion` | α, β y las métricas del modelo final en validación |
| 6 `test <modelo>` | `test` | Métricas de cada modelo en el test |
| 6 `clientes nuevos <modelo>` | `clientes_nuevos` | Hit@10 de cada modelo con clientes nuevos |

La corrida principal guarda además los cortes, los pesos elegidos, la línea de base del negocio y, en **Artifacts**, el modelo (`modelo/recomendador.pkl`) y las tablas (`reports/`).

Búsquedas útiles en la interfaz:
- `tags.etapa = "test"`: seleccionar las 6 corridas y apretar **Compare** para ver los modelos lado a lado.
- `tags.etapa = "validacion"`: en **Compare**, el gráfico de contorno muestra la grilla de α y β.

## Streamlit: página "Cliente nuevo"

```bash
streamlit run app/streamlit_app.py
```

La app tiene dos páginas en el menú lateral:

| Página | Para qué |
|---|---|
| **streamlit app** (Alan) | Clientes del dataset original: ficha, historial, recomendaciones y resultados del modelo |
| **cliente nuevo** (Ammiel) | Clientes que no estaban en el entrenamiento |

En **cliente nuevo** hay tres formas de cargar al cliente:

1. **Cliente nuevo real:** uno de los 907 clientes que compraron por primera vez después del corte. Se le da solo su primer pedido y la columna "¿lo compró después?" marca los aciertos. Ejemplo: el cliente 96321 (compró una notebook HP y un celular) recibe 10 recomendaciones y acierta la número 5.
2. **Elegir productos a mano:** se arma la compra de un cliente inventado buscando por SKU, categoría o marca.
3. **Subir un CSV** con una columna `sku`, un producto por fila. Hay tres ejemplos en [`app/ejemplos/`](../app/ejemplos): `cliente_celular.csv`, `cliente_notebook_y_celular.csv` y `cliente_ropa.csv` (incluye talles, que se unifican solos con su producto base).

No hace falta reentrenar: el modelo compara los productos comprados con todo el catálogo (`Recomendador.recomendar_productos`). Los SKUs que el modelo no conoce se avisan y no se usan.

Desde Python:

```python
import pickle
from src import recomendador as r

with open("models/recomendador.pkl", "rb") as archivo:
    modelo = pickle.load(archivo)

modelo.recomendar_productos(["COMHP5A7C585399BA5", "MATTEL5A7D77470CE0B"])
```

## Tests

```bash
pytest
```

69 tests: los del módulo de Alan, más los de clientes nuevos (recomendar a partir de productos, unificación de talles, SKUs desconocidos, guardado del modelo y la evaluación con clientes nuevos).

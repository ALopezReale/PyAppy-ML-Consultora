# Guía de ejecución

Cómo instalar el entorno, generar el dataset limpio, abrir la app y correr los tests. Los hallazgos están en el [README](../README.md).

## Requisitos

- **Python 3.12 o superior.** La versión de numpy de `requirements.txt` no se instala en 3.11 ni en versiones anteriores. Revisa la tuya con `python3 --version` (en Windows, `python --version`).
- El dataset [Pakistan's Largest E-Commerce Dataset (Kaggle)](https://www.kaggle.com/datasets/zusmani/pakistans-largest-ecommerce-dataset). No se sube al repo.

## Instalación

Desde la raíz del repo:

```bash
# Mac / Linux
python3 -m venv PyAppy
source PyAppy/bin/activate

# Windows
python -m venv PyAppy
PyAppy\Scripts\activate

# Ambos
pip install -r requirements.txt
```

Después descarga el CSV de Kaggle y guárdalo **con este nombre exacto**:

```
data/raw/Pakistan Largest Ecommerce Dataset.csv
```

## ETL: generar el dataset limpio

Abre `notebooks/01_ETL.ipynb` y ejecútalo de principio a fin. **En VS Code o Jupyter, elige como kernel el Python del entorno `PyAppy/`.** Con otro Python va a faltar `pyarrow` y el guardado falla.

También se puede ejecutar desde la terminal, con el entorno activado:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/01_ETL.ipynb
```

Genera `data/processed/transacciones_limpias.parquet` (582.701 filas), que es la entrada del EDA y del modelado. Para leerlo:

```python
import pandas as pd
df = pd.read_parquet("data/processed/transacciones_limpias.parquet")
compras = df[df["es_compra_valida"]]   # solo compras concretadas
```

La documentación del ETL está en `docs/`:
- `diccionario_datos.md`: qué significa cada columna.
- `decisiones_etl.md`: cada decisión de limpieza, su criterio y su impacto.
- `bitacora_etl.md`: filas afectadas en cada paso (la regenera el notebook).

## App de Streamlit

La app muestra las recomendaciones del modelo para cualquier cliente de perfil intermedio, los resultados de la evaluación y una página para probar con clientes nuevos. Desde la raíz del repo, con el entorno activado:

```bash
streamlit run app/streamlit_app.py   # abre la app en http://localhost:8501
```

El modelo entrenado (`models/recomendador.pkl`) y las tablas de resultados (`reports/`) ya vienen en el repo, porque los necesita la app publicada en Streamlit Cloud. Para volver a generarlos (por ejemplo, si cambia el modelo):

```bash
python -m src.entrenar               # regenera models/ y reports/ y registra la corrida en MLflow (tarda alrededor de 1 minuto)
```

El entrenamiento lee `data/processed/transacciones_sin_distribuidores.parquet`, que ya viene en el repo. Si faltan `models/` o `reports/`, la app muestra un aviso con el comando para generarlos. Para cerrarla, `Ctrl + C` en la terminal.

Cómo funciona el pipeline, el plan de validación de α y β y lo que queda registrado en MLflow está en [`mlflow_y_streamlit.md`](mlflow_y_streamlit.md).

En la barra lateral se elige el modelo (por defecto, el final: Híbrido + popularidad) y cuántos productos recomendar (de 5 a 20). La app tiene dos pestañas:

- **Recomendaciones por cliente:** se elige un cliente y se ven sus pedidos, su recencia (días desde su última compra hasta el corte), lo que compró antes y los productos recomendados con su puntaje. La columna "marca nueva" indica si el cliente nunca compró esa marca.
- **Resultados del modelo:** el punto de partida del negocio (recompra y paso a alto perfil), el Hit@10 de cada modelo con su intervalo de confianza, el acierto según la recencia del cliente y la grilla de validación con la que se eligieron α y β.

En el menú lateral también está la página **cliente nuevo**, para clientes que no estaban en el entrenamiento: se elige uno de los 907 clientes nuevos reales, se arma una compra a mano o se sube un CSV con una columna `sku` (hay ejemplos en `app/ejemplos/`). El detalle está en [`mlflow_y_streamlit.md`](mlflow_y_streamlit.md#streamlit-página-cliente-nuevo).

## Tests

Desde la raíz del repo, con el entorno activado:

```bash
pytest              # todos los tests
pytest -v           # con el nombre de cada test
pytest -m "not datos"   # solo los casos borde (no necesitan el dataset)
```

Los tests marcados `datos` (integridad del dataset limpio y regresión del recomendador) se saltan solos si falta el parquet que necesitan.

## Estructura

```
data/raw/        # CSV de Kaggle (no se sube)
data/processed/  # salida del ETL y del EDA (solo se sube transacciones_sin_distribuidores.parquet)
notebooks/       # 01_ETL, 02_EDA, 03_modelado
src/             # limpieza.py (ETL), recomendador.py (modelo), entrenar.py (entrenamiento con MLflow)
app/             # streamlit_app.py, pages/cliente_nuevo.py y ejemplos/ (CSV de prueba)
tests/           # test_limpieza.py, test_recomendador.py
docs/            # diccionario de datos, decisiones, modelado, MLflow y Streamlit, y esta guía
models/          # modelo entrenado (lo genera src/entrenar.py; se sube para la app online)
reports/         # métricas y tablas de resultados (lo genera src/entrenar.py; se sube para la app online)
mlflow.db        # registro de corridas de MLflow (lo genera src/entrenar.py, no se sube)
```

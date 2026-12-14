"""Página "Cliente nuevo": recomendaciones para clientes que NO estaban en el entrenamiento.

Streamlit la agrega sola al menú lateral de la app (por estar en app/pages/).
La página principal (app/streamlit_app.py) prueba el modelo con los clientes del
dataset original; esta lo prueba con datos nuevos, de tres formas:

    1. Cliente nuevo real: alguien que compró por primera vez DESPUÉS del corte, así
       que el modelo nunca lo vio. Se le da solo su primer pedido y se verifica la
       lista contra lo que compró después.
    2. Elegir productos a mano: se arma la compra de un cliente inventado.
    3. Subir un CSV: un archivo con una columna `sku` (hay ejemplos en app/ejemplos/).

No hace falta reentrenar: el modelo compara lo que compró el cliente con todo el
catálogo (ver Recomendador.recomendar_productos en src/recomendador.py).
"""

import pickle
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))   # para importar src/ al ejecutar desde cualquier carpeta

from src import recomendador as r  # noqa: E402

RUTA_MODELO = RAIZ / "models" / "recomendador.pkl"
RUTA_RESULTADOS = RAIZ / "reports" / "clientes_nuevos.csv"
CARPETA_EJEMPLOS = RAIZ / "app" / "ejemplos"
CLIENTE_INICIAL = 96321          # compró una notebook y un celular; el modelo acierta su compra siguiente

# Misma paleta que la página principal
AQUA, GRIS = "#00b894", "#b8b8b8"

st.set_page_config(page_title="Cliente nuevo · Recomendador PyAppy", layout="wide")


def numero(valor: float, decimales: int = 0) -> str:
    """Formato español: punto de miles y coma decimal (16.916 · 9,4)."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


# --------------------------------------------------------------------------
# Carga de datos (una sola vez: Streamlit los guarda en caché)
# --------------------------------------------------------------------------

@st.cache_resource
def cargar_modelo() -> r.Recomendador:
    with open(RUTA_MODELO, "rb") as archivo:
        return pickle.load(archivo)


@st.cache_data
def cargar_clientes_nuevos(_recomendador: r.Recomendador) -> pd.DataFrame:
    """Clientes cuya primera compra es posterior al corte (ver r.clientes_nuevos).

    El guion bajo en `_recomendador` le dice a Streamlit que no use ese argumento para la caché.
    """
    return r.clientes_nuevos(_recomendador, r.cargar_datos())


def leer_skus_csv(archivo) -> list[str]:
    """Lee un CSV con una columna `sku` (un producto por fila)."""
    tabla = pd.read_csv(archivo)
    tabla.columns = [columna.strip().lower() for columna in tabla.columns]
    if "sku" not in tabla.columns:
        raise ValueError("El CSV tiene que tener una columna llamada sku.")
    return tabla["sku"].dropna().astype(str).str.strip().tolist()


def mostrar_recomendaciones(recomendaciones: pd.DataFrame, marcas_conocidas: set,
                            comprados_despues: set | None = None) -> None:
    """Tabla de recomendaciones. Si se pasa `comprados_despues`, marca los aciertos."""
    recomendaciones = recomendaciones.copy()
    recomendaciones.insert(0, "#", range(1, len(recomendaciones) + 1))
    recomendaciones["marca nueva"] = ~recomendaciones["marca"].isin(marcas_conocidas)
    columnas = {
        "precio": st.column_config.NumberColumn("precio (PKR)", format="%.0f"),
        "puntaje": st.column_config.ProgressColumn(
            "puntaje", min_value=0.0, format="%.3f",
            max_value=float(max(recomendaciones["puntaje"].max(), 1e-9))),
        "marca nueva": st.column_config.CheckboxColumn(
            "marca nueva", help="El cliente nunca compró esta marca: ayuda a descubrir productos."),
    }
    if comprados_despues is not None:
        # Va segunda, al lado del número, para que se vea sin desplazar la tabla
        recomendaciones.insert(1, "¿lo compró después?", recomendaciones["producto"].isin(comprados_despues))
        columnas["¿lo compró después?"] = st.column_config.CheckboxColumn(
            "¿lo compró después?", help="Lo compró en un pedido posterior, que el modelo no conocía: es un acierto.")
    st.dataframe(recomendaciones, hide_index=True, width="stretch", column_config=columnas)
    if comprados_despues is not None:
        aciertos = int(recomendaciones["¿lo compró después?"].sum())
        if aciertos:
            st.success(f"**{aciertos} acierto{'s' if aciertos > 1 else ''}**: el cliente compró después "
                       f"{'esos productos' if aciertos > 1 else 'ese producto'} de su lista.")
        else:
            st.info("Sin aciertos en esta lista: el cliente compró otras cosas después. Es lo más común: "
                    "con clientes nuevos el modelo acierta a alrededor de 1 de cada 5.")


if not RUTA_MODELO.exists():
    st.error("Falta el modelo entrenado. Desde la raíz del repo, corre primero:")
    st.code("python -m src.entrenar", language="bash")
    st.stop()

recomendador = cargar_modelo()

# --------------------------------------------------------------------------
# Encabezado y controles
# --------------------------------------------------------------------------

st.title("Recomendaciones para un cliente nuevo")
st.caption(
    "Clientes que **no estaban en el entrenamiento**. No hace falta reentrenar: alcanza con saber qué "
    f"compró, porque el modelo compara esos productos con todo el catálogo. Modelo entrenado con datos "
    f"hasta el **{recomendador.corte_:%d/%m/%Y}**."
)

with st.sidebar:
    st.header("Opciones")
    modelo = st.selectbox("Modelo", r.MODELOS, index=r.MODELOS.index(r.MODELO_FINAL),
                          help="El modelo final es Híbrido + popularidad. Los demás sirven para comparar.")
    k = st.slider("Cantidad de recomendaciones", min_value=5, max_value=20, value=recomendador.k)

origen = st.radio(
    "¿De dónde salen los datos del cliente?",
    ["Cliente nuevo real", "Elegir productos a mano", "Subir un CSV"],
    horizontal=True,
    captions=["Compró por primera vez después del corte: se puede verificar",
              "Armar la compra de un cliente inventado",
              "Un archivo con una columna sku"],
)

# --------------------------------------------------------------------------
# Datos del cliente según el origen elegido
# --------------------------------------------------------------------------

skus, comprados_despues = [], None
if origen == "Cliente nuevo real":
    nuevos = cargar_clientes_nuevos(recomendador)
    ids_nuevos = nuevos.index.tolist()
    cliente = st.selectbox(
        f"Cliente nuevo ({numero(len(ids_nuevos))} que compraron por primera vez después del corte "
        "y volvieron a comprar; se puede escribir para buscar)",
        ids_nuevos,
        index=ids_nuevos.index(CLIENTE_INICIAL) if CLIENTE_INICIAL in ids_nuevos else 0,
        format_func=lambda c: (f"{c} · primer pedido el {nuevos.loc[c, 'fecha_primer_pedido']:%d/%m/%Y} · "
                               f"{len(nuevos.loc[c, 'skus_primer_pedido'])} producto(s)"),
    )
    skus = nuevos.loc[cliente, "skus_primer_pedido"]
    comprados_despues = nuevos.loc[cliente, "productos_despues"]
    st.caption("Al modelo se le da **solo su primer pedido**. Después se compara la lista con lo que "
               "compró en sus pedidos siguientes, que el modelo no conoce.")

elif origen == "Elegir productos a mano":
    catalogo = recomendador.catalogo_.sort_values("compradores", ascending=False)
    etiquetas = {fila.producto: f"{fila.producto} · {fila.categoria} · {fila.marca} · PKR {numero(fila.precio)}"
                 for fila in catalogo.itertuples()}
    skus = st.multiselect("Productos que compró (se puede escribir para buscar por SKU, categoría o marca)",
                          list(etiquetas), format_func=etiquetas.get,
                          placeholder="Por ejemplo: Mobiles & Tablets, matsam, Soghaat...")

else:
    archivo = st.file_uploader("CSV con una columna sku (un producto por fila)", type="csv")
    ejemplos = sorted(CARPETA_EJEMPLOS.glob("*.csv")) if CARPETA_EJEMPLOS.exists() else []
    if ejemplos:
        st.caption("¿No tenés uno? Descargá un ejemplo y subilo:")
        for columna, ejemplo in zip(st.columns(len(ejemplos)), ejemplos):
            columna.download_button(ejemplo.stem.replace("_", " "), ejemplo.read_bytes(),
                                    file_name=ejemplo.name, mime="text/csv")
    if archivo is not None:
        try:
            skus = leer_skus_csv(archivo)
        except ValueError as error:
            st.error(str(error))

# --------------------------------------------------------------------------
# Recomendaciones
# --------------------------------------------------------------------------

if not skus:
    st.info("Cargá al menos un producto para ver las recomendaciones.")
else:
    idx_comprados, desconocidos = recomendador.idx_de_productos(skus)
    if desconocidos:
        st.warning(f"{len(desconocidos)} producto(s) no están en el catálogo del modelo y no se usan: "
                   + ", ".join(desconocidos[:10]))
    if len(idx_comprados) == 0:
        st.error("Ninguno de los productos está en el catálogo del modelo. Para un cliente así "
                 "corresponde recomendar lo más vendido (popularidad).")
    else:
        compras = recomendador.catalogo_.loc[idx_comprados, ["producto", "marca", "categoria", "precio"]]
        col_compras, col_recomendaciones = st.columns([2, 3])
        with col_compras:
            st.subheader("Lo que compró")
            st.dataframe(compras, hide_index=True, width="stretch",
                         column_config={"precio": st.column_config.NumberColumn("precio (PKR)", format="%.0f")})
        with col_recomendaciones:
            st.subheader(f"Recomendaciones · {modelo}")
            mostrar_recomendaciones(recomendador.recomendar_productos(skus, modelo=modelo, k=k),
                                    set(compras["marca"]), comprados_despues)
st.caption("Solo se recomiendan productos con ventas en los 90 días previos al corte y nunca algo que el "
           "cliente ya compró. Los talles (-S, -XL...) se unifican con su producto base.")

# --------------------------------------------------------------------------
# Resultado de la prueba con todos los clientes nuevos (lo calcula src/entrenar.py)
# --------------------------------------------------------------------------

if RUTA_RESULTADOS.exists():
    st.divider()
    st.subheader("¿Funciona con clientes nuevos? Prueba con todos")
    resultados = pd.read_csv(RUTA_RESULTADOS, index_col="modelo")
    datos = resultados.reset_index().rename(columns={
        "Hit@10": "hit", "Hit@10 IC inf": "ic_inf", "Hit@10 IC sup": "ic_sup"})
    datos["es_final"] = datos["modelo"] == r.MODELO_FINAL
    orden = datos.sort_values("hit", ascending=False)["modelo"].tolist()
    eje_y = alt.Y("modelo:N", sort=orden, title=None, axis=alt.Axis(labelLimit=260))
    barras = alt.Chart(datos).mark_bar(cornerRadiusEnd=4, height=22).encode(
        x=alt.X("hit:Q", title="Hit@10 (%)", axis=alt.Axis(grid=True, gridOpacity=0.3)),
        y=eje_y,
        color=alt.condition("datum.es_final", alt.value(AQUA), alt.value(GRIS)),
        tooltip=[alt.Tooltip("modelo:N", title="Modelo"),
                 alt.Tooltip("hit:Q", title="Hit@10 (%)", format=".2f"),
                 alt.Tooltip("ic_inf:Q", title="IC 95 % desde", format=".2f"),
                 alt.Tooltip("ic_sup:Q", title="IC 95 % hasta", format=".2f")],
    )
    intervalos = alt.Chart(datos).mark_rule(strokeWidth=2, color="#555555").encode(
        x="ic_inf:Q", x2="ic_sup:Q", y=eje_y)
    etiquetas_hit = alt.Chart(datos).mark_text(align="left", dx=6, color="#333333").encode(
        x="ic_sup:Q", y=eje_y, text=alt.Text("hit:Q", format=".1f"))
    st.altair_chart((barras + intervalos + etiquetas_hit).properties(height=230), width="stretch")
    final = resultados.loc[r.MODELO_FINAL]
    st.markdown(
        f"Se tomaron los **{numero(final['clientes'])} clientes** que compraron por primera vez después del "
        f"corte y volvieron a comprar. Con **solo su primer pedido**, el modelo final acertó algo de lo que "
        f"compraron después al **{numero(final['Hit@10'], 1)} %** de ellos "
        f"(IC 95 %: {numero(final['Hit@10 IC inf'], 1)} a {numero(final['Hit@10 IC sup'], 1)} %). "
        "Muchos aciertos son productos de la misma marca y categoría que el primer pedido "
        "(por ejemplo, otro celular de la misma marca).")

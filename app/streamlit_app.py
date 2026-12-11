"""App de demostración del recomendador de productos.

Ejecutar desde la raíz del repo, con el entorno activado:
    streamlit run app/streamlit_app.py

Necesita los archivos que genera el entrenamiento (python -m src.entrenar):
    models/recomendador.pkl   modelo entrenado (no se reentrena al abrir la app)
    reports/                  métricas y tablas de resultados

Dos pestañas:
    1. Recomendaciones por cliente: ficha del cliente, lo que compró y sus recomendaciones.
    2. Resultados del modelo: métricas en test, recencia, línea de base y elección de α y β.
"""

import json
import pickle
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))   # para importar src/ al ejecutar desde cualquier carpeta

from src import recomendador as r  # noqa: E402

RUTA_MODELO = RAIZ / "models" / "recomendador.pkl"
CARPETA_REPORTES = RAIZ / "reports"
DIAS_RECIENTE = 30      # el modelo acierta más con quien compró en los últimos 30 días
DIAS_DORMIDO = 180      # más de 6 meses sin comprar: corresponde reactivación

# Paleta de colores
AZUL, NARANJA, AQUA = "#257de0", "#f47230", "#00b894"
GRIS = "#b8b8b8"
COLOR_POR_MODELO = {
    "Popularidad 90 d por categoría": AZUL,
    "Híbrido": NARANJA,
    "Híbrido + popularidad": AQUA,
}

st.set_page_config(page_title="Recomendador PyAppy", layout="wide")


def numero(valor: float, decimales: int = 0) -> str:
    """Formato español: punto de miles y coma decimal (16.916 · 9,4)."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def porcentaje(fraccion: float) -> str:
    """0.0935 -> '9,4 %'."""
    return f"{numero(fraccion * 100, 1)} %"


def peso(valor: float) -> str:
    """0.25 -> '0,25' (pesos α y β)."""
    return f"{valor:g}".replace(".", ",")


# --------------------------------------------------------------------------
# Carga de datos (una sola vez: Streamlit los guarda en caché)
# --------------------------------------------------------------------------

@st.cache_resource
def cargar_modelo() -> r.Recomendador:
    with open(RUTA_MODELO, "rb") as archivo:
        return pickle.load(archivo)


@st.cache_data
def cargar_clientes(corte: pd.Timestamp) -> pd.DataFrame:
    """Perfil, pedidos y recencia de cada cliente a la fecha de corte del modelo.

    El modelo guardado no trae estos datos, así que se recalculan con el parquet,
    usando solo compras anteriores al corte (igual que en el entrenamiento).
    """
    transacciones = r.cargar_datos()
    feature_engineering = r.FeatureEngineeringClientes(corte).fit(transacciones)
    validas = r.filtrar_validas(transacciones)
    previas = validas[validas["created_at"] < corte]
    return pd.DataFrame({
        "perfil": feature_engineering.perfil_.astype(str),
        "pedidos": previas.groupby("customer_id")["increment_id"].nunique(),
        "recencia_dias": feature_engineering.recencia_,
        "ultima_compra": previas.groupby("customer_id")["created_at"].max(),
    })


@st.cache_data
def cargar_reportes() -> dict:
    return {
        "metricas": pd.read_csv(CARPETA_REPORTES / "metricas_modelos.csv", index_col="modelo"),
        "recencia": pd.read_csv(CARPETA_REPORTES / "hit_por_recencia.csv"),
        "grilla": pd.read_csv(CARPETA_REPORTES / "grilla_validacion.csv"),
        "linea_base": json.loads((CARPETA_REPORTES / "linea_base.json").read_text()),
    }


if not RUTA_MODELO.exists() or not CARPETA_REPORTES.exists():
    st.error("Falta el modelo entrenado. Desde la raíz del repo, corre primero:")
    st.code("python -m src.entrenar", language="bash")
    st.stop()

recomendador = cargar_modelo()
clientes = cargar_clientes(recomendador.corte_)
reportes = cargar_reportes()

# Clientes que se pueden consultar: intermedios al corte (el público objetivo) con historial en el modelo
con_historial = clientes.index.isin(recomendador.posicion_cliente_.index)
intermedios = clientes[con_historial & (clientes["perfil"] == "Perfil intermedio")].index.tolist()

# Hit@10 del modelo final en el tramo más reciente y en el más dormido (para los avisos de la ficha)
hit_por_tramo = reportes["recencia"].set_index("recencia")[r.MODELO_FINAL]
hit_reciente, hit_dormido = hit_por_tramo.iloc[0], hit_por_tramo.iloc[-1]

# Cliente que se muestra al abrir: un intermedio que compró hace poco (el caso de uso del recomendador)
recientes = clientes.loc[intermedios].query("recencia_dias <= @DIAS_RECIENTE")
cliente_inicial = recientes.index[0] if len(recientes) else intermedios[0]

# --------------------------------------------------------------------------
# Encabezado y controles
# --------------------------------------------------------------------------

st.title("Recomendador de productos")
st.caption(
    f"PyAppy ML Consultora · Objetivo: que los clientes de **perfil intermedio** (2 a 4 pedidos) "
    f"compren más seguido. Datos al corte del **{recomendador.corte_:%d/%m/%Y}**."
)

with st.sidebar:
    st.header("Opciones")
    modelo = st.selectbox("Modelo", r.MODELOS, index=r.MODELOS.index(r.MODELO_FINAL),
                          help="El modelo final es Híbrido + popularidad. Los demás sirven para comparar.")
    k = st.slider("Cantidad de recomendaciones", min_value=5, max_value=20, value=recomendador.k)

pestana_cliente, pestana_resultados = st.tabs(["Recomendaciones por cliente", "Resultados del modelo"])

# --------------------------------------------------------------------------
# Pestaña 1: recomendaciones por cliente
# --------------------------------------------------------------------------

with pestana_cliente:
    cliente = st.selectbox(
        f"Cliente de perfil intermedio ({numero(len(intermedios))} disponibles; se puede escribir para buscar)",
        intermedios,
        index=intermedios.index(cliente_inicial),
    )
    ficha = clientes.loc[cliente]

    col_perfil, col_pedidos, col_recencia, col_productos = st.columns(4)
    col_perfil.metric("Perfil al corte", ficha["perfil"])
    col_pedidos.metric("Pedidos antes del corte", int(ficha["pedidos"]))
    col_recencia.metric("Días desde su última compra", int(ficha["recencia_dias"]))
    historial = recomendador.historial(cliente)
    col_productos.metric("Productos distintos comprados", len(historial))

    if ficha["recencia_dias"] <= DIAS_RECIENTE:
        st.success(f"Compró hace {int(ficha['recencia_dias'])} días: es el mejor momento para recomendarle. "
                   f"Con quienes compraron en los últimos 30 días el modelo acierta al {numero(hit_reciente, 1)} % "
                   f"(contra {numero(hit_dormido, 1)} % con los que llevan más de 6 meses).")
    elif ficha["recencia_dias"] > DIAS_DORMIDO:
        st.warning(f"Lleva {int(ficha['recencia_dias'])} días sin comprar (más de 6 meses). "
                   "Con clientes dormidos el modelo acierta poco: conviene una campaña de reactivación.")

    col_historial, col_recomendaciones = st.columns([2, 3])
    with col_historial:
        st.subheader("Lo que compró antes")
        st.dataframe(historial, hide_index=True, width="stretch",
                     column_config={"precio": st.column_config.NumberColumn("precio (PKR)", format="%.0f")})
    with col_recomendaciones:
        st.subheader(f"Recomendaciones · {modelo}")
        recomendaciones = recomendador.recomendar(cliente, modelo=modelo, k=k)
        marcas_conocidas = set(historial["marca"])
        recomendaciones.insert(0, "#", range(1, len(recomendaciones) + 1))
        recomendaciones["marca nueva"] = ~recomendaciones["marca"].isin(marcas_conocidas)
        st.dataframe(recomendaciones, hide_index=True, width="stretch",
                     column_config={
                         "precio": st.column_config.NumberColumn("precio (PKR)", format="%.0f"),
                         "puntaje": st.column_config.ProgressColumn("puntaje", min_value=0.0,
                                                                    max_value=float(max(recomendaciones["puntaje"].max(), 1e-9)),
                                                                    format="%.3f"),
                         "marca nueva": st.column_config.CheckboxColumn(
                             "marca nueva", help="El cliente nunca compró esta marca: ayuda a descubrir productos."),
                     })
    st.caption("Solo se recomiendan productos con ventas en los 90 días previos y nunca algo que el cliente ya compró.")

# --------------------------------------------------------------------------
# Pestaña 2: resultados del modelo
# --------------------------------------------------------------------------

with pestana_resultados:
    linea_base = reportes["linea_base"]
    metricas = reportes["metricas"]
    final = metricas.loc[r.MODELO_FINAL]

    st.subheader("Punto de partida y resultado")
    col_1, col_2, col_3, col_4 = st.columns(4)
    col_1.metric("Intermedios al corte", numero(linea_base['intermedios_al_corte']))
    col_2.metric("Volvieron a comprar (sin recomendador)", porcentaje(linea_base['tasa_recompra']))
    col_3.metric("Llegaron a alto perfil (sin recomendador)", porcentaje(linea_base['tasa_paso_a_alto']))
    col_4.metric("Hit@10 del modelo final", f"{numero(final['Hit@10'], 1)} %",
                 help="% de clientes con al menos un acierto entre sus 10 recomendaciones.")

    # --- Hit@10 por modelo con su intervalo de confianza
    st.subheader("Hit@10 por modelo (test)")
    datos_hit = metricas.reset_index().rename(columns={
        "Hit@10": "hit", "Hit@10 IC inf": "ic_inf", "Hit@10 IC sup": "ic_sup"})
    datos_hit["es_final"] = datos_hit["modelo"] == r.MODELO_FINAL
    orden = datos_hit.sort_values("hit", ascending=False)["modelo"].tolist()
    eje_y = alt.Y("modelo:N", sort=orden, title=None, axis=alt.Axis(labelLimit=260))
    tooltip = [alt.Tooltip("modelo:N", title="Modelo"),
               alt.Tooltip("hit:Q", title="Hit@10 (%)", format=".2f"),
               alt.Tooltip("ic_inf:Q", title="IC 95 % desde", format=".2f"),
               alt.Tooltip("ic_sup:Q", title="IC 95 % hasta", format=".2f")]
    barras = alt.Chart(datos_hit).mark_bar(cornerRadiusEnd=4, height=22).encode(
        x=alt.X("hit:Q", title="Hit@10 (%)", axis=alt.Axis(grid=True, gridOpacity=0.3)),
        y=eje_y,
        color=alt.condition("datum.es_final", alt.value(AQUA), alt.value(GRIS)),
        tooltip=tooltip,
    )
    intervalos = alt.Chart(datos_hit).mark_rule(strokeWidth=2, color="#555555").encode(
        x="ic_inf:Q", x2="ic_sup:Q", y=eje_y, tooltip=tooltip)
    etiquetas = alt.Chart(datos_hit).mark_text(align="left", dx=6, color="#333333").encode(
        x="ic_sup:Q", y=eje_y, text=alt.Text("hit:Q", format=".1f"))
    st.altair_chart((barras + intervalos + etiquetas).properties(height=230), width="stretch")
    with st.expander("Todas las métricas (%)"):
        st.dataframe(metricas.round(2), width="stretch")
        st.caption("NDCG premia que el acierto esté arriba en la lista. Cobertura: % del catálogo activo "
                   "que aparece en alguna lista. Novedad: % de recomendaciones de marcas que el cliente no compró.")

    # --- Hit@10 por recencia
    st.subheader("La recencia es lo que más importa")
    recencia = reportes["recencia"]
    modelos_recencia = [m for m in COLOR_POR_MODELO if m in recencia.columns]
    datos_recencia = recencia.melt(id_vars=["recencia", "clientes evaluados"], value_vars=modelos_recencia,
                                   var_name="modelo", value_name="hit")
    tramos = recencia["recencia"].tolist()
    grafico_recencia = alt.Chart(datos_recencia).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("recencia:N", sort=tramos, title="Días desde la última compra al corte",
                axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("modelo:N", sort=modelos_recencia),
        y=alt.Y("hit:Q", title="Hit@10 (%)", axis=alt.Axis(grid=True, gridOpacity=0.3)),
        color=alt.Color("modelo:N", sort=modelos_recencia, title="Modelo",
                        scale=alt.Scale(domain=modelos_recencia,
                                        range=[COLOR_POR_MODELO[m] for m in modelos_recencia]),
                        legend=alt.Legend(orient="top", labelLimit=260)),
        tooltip=[alt.Tooltip("recencia:N", title="Recencia"),
                 alt.Tooltip("modelo:N", title="Modelo"),
                 alt.Tooltip("hit:Q", title="Hit@10 (%)", format=".1f"),
                 alt.Tooltip("clientes evaluados:Q", title="Clientes en el tramo")],
    ).properties(height=300)
    st.altair_chart(grafico_recencia, width="stretch")
    st.caption("Recomendación para el negocio: enviar las recomendaciones dentro de los 30 días "
               "posteriores a cada compra. A los clientes dormidos les corresponde reactivación.")

    # --- Elección de α y β
    st.subheader("Cómo se eligieron α y β (validación)")
    grilla = reportes["grilla"]
    mapa = alt.Chart(grilla).mark_rect(stroke="white", strokeWidth=2).encode(
        x=alt.X("alfa:O", title="α (peso del colaborativo frente al contenido)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("beta:O", title="β (peso del híbrido frente a la popularidad)", sort="descending"),
        color=alt.Color("Hit@10:Q", title="Hit@10 (%)", scale=alt.Scale(scheme="blues")),
        tooltip=[alt.Tooltip("alfa:O", title="α"), alt.Tooltip("beta:O", title="β"),
                 alt.Tooltip("Hit@10:Q", title="Hit@10 (%)", format=".2f"),
                 alt.Tooltip("NDCG@10:Q", title="NDCG@10", format=".2f")],
    )
    valores = alt.Chart(grilla).mark_text(fontSize=12).encode(
        x="alfa:O", y=alt.Y("beta:O", sort="descending"),
        text=alt.Text("Hit@10:Q", format=".1f"),
        color=alt.condition("datum['Hit@10'] > 7.5", alt.value("white"), alt.value("#191919")),
    )
    st.altair_chart((mapa + valores).properties(height=320), width="stretch")
    mejor = grilla.sort_values(["Hit@10", "NDCG@10"], ascending=False).iloc[0]
    resumen = (f"Se probaron {len(grilla)} combinaciones con datos de validación (anteriores al corte de test). "
               f"La mejor fue α = {peso(mejor['alfa'])}, β = {peso(mejor['beta'])} ({numero(mejor['Hit@10'], 1)} %)")
    if (mejor["alfa"], mejor["beta"]) == (recomendador.alfa, recomendador.beta):
        resumen += ", y su ventaja fue clara, así que es la que usa el modelo final."
    else:
        resumen += (", pero su ventaja sobre los pesos iguales no fue estadísticamente clara, así que el "
                    f"modelo final usa **α = {peso(recomendador.alfa)} y β = {peso(recomendador.beta)}**.")
    st.markdown(resumen)

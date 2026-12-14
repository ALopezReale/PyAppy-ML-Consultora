"""Sistema de recomendación de productos para clientes de perfil intermedio.

Es la lógica de notebooks/03_modelado.ipynb llevada a funciones y clases
reutilizables, para que la usen el script de entrenamiento (con MLflow), la app
de Streamlit y los tests. La lógica es la misma, con una diferencia: los empates
de puntaje se resuelven con una regla fija (ver `Recomendador.top_k`), así que los
resultados no dependen de la computadora. El modelo final da el mismo Hit@10 (7,54 %).

Flujo:
    transacciones = cargar_datos()                       # parquet del EDA
    corte         = fecha_corte(transacciones)           # 80 % de las compras quedan antes
    particion     = particionar(transacciones, corte)    # train / test sin fuga de información
    recomendador  = Recomendador().fit(particion.train, filtrar_validas(transacciones),
                                       corte, particion.producto_base)
    recomendador.recomendar(cliente)                     # 10 productos para un cliente
    resultados, por_cliente = evaluar(recomendador, particion.train, particion.test)

Modelos (todos puntúan cada producto del catálogo; la lista son los K de mayor puntaje):
    Popularidad 90 d               lo más vendido en los 90 días previos al corte, igual para todos
    Popularidad 90 d por categoría lo anterior ponderado por las categorías que compra el cliente
    Colaborativo                   similitud coseno producto-producto ("quien compró A compró B")
    Contenido                      TF-IDF de marca, palabras del nombre, categoría y rango de precio
    Híbrido                        α · colaborativo + (1 − α) · contenido
    Híbrido + popularidad          β · híbrido + (1 − β) · popularidad por categoría  (modelo final)

Convención: los productos se identifican por su posición (fila) en el catálogo.
Las variables `idx_...` son arrays de esas posiciones.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

RAIZ = Path(__file__).resolve().parents[1]
RUTA_DATOS = RAIZ / "data/processed/transacciones_sin_distribuidores.parquet"

PERFILES = ["Bajo perfil", "Perfil intermedio", "Alto perfil"]
MODELOS = [
    "Popularidad 90 d",
    "Popularidad 90 d por categoría",
    "Colaborativo",
    "Contenido",
    "Híbrido",
    "Híbrido + popularidad",
]
MODELO_FINAL = "Híbrido + popularidad"

# Variantes de un mismo producto: talles (-S, -M, -XL...) al final del SKU.
PATRON_TALLE = re.compile(r"-(XXXL|XXL|XL|L|M|S|XS)$", re.IGNORECASE)
# SKUs tipo MATSAM59DB75ADB2F80: prefijo de letras (≈ categoría + marca) y un código hexadecimal.
PATRON_SKU_CODIGO = re.compile(r"^([A-Za-z]+?)(5[0-9A-F]{10,})")


# --------------------------------------------------------------------------
# Datos y feature engineering de clientes
# --------------------------------------------------------------------------

def cargar_datos(ruta: str | Path = RUTA_DATOS) -> pd.DataFrame:
    """Lee el parquet que genera notebooks/02_EDA.ipynb (transacciones sin distribuidores)."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(
            f"No está {ruta}. Corre 01_ETL.ipynb y 02_EDA.ipynb y mueve "
            "transacciones_sin_distribuidores.parquet a data/processed/."
        )
    return pd.read_parquet(ruta)


def filtrar_validas(transacciones: pd.DataFrame) -> pd.DataFrame:
    """Compras válidas (venta concretada) sin las cuentas internas de la tienda."""
    return transacciones[transacciones["es_compra_valida"] & ~transacciones["cuenta_interna_probable"]]


def fecha_corte(transacciones: pd.DataFrame, cuantil: float = 0.8) -> pd.Timestamp:
    """Fecha que deja `cuantil` de las compras válidas antes (split temporal)."""
    return filtrar_validas(transacciones)["created_at"].quantile(cuantil)


class FeatureEngineeringClientes(BaseEstimator, TransformerMixin):
    """Perfil y recencia de cada cliente a la fecha de corte, y filtro de clientes.

    `fit` usa solo los pedidos válidos ANTERIORES al corte: no se usan
    `perfil_cliente` ni `recencia_dias` del EDA porque miran todo el período
    (sería usar información del futuro).
    `transform` deja las compras válidas de los clientes de perfil intermedio y
    alto al corte (sin bajo perfil ni clientes que aún no habían comprado).
    """

    PERFILES = PERFILES

    def __init__(self, corte):
        self.corte = corte

    def fit(self, transacciones, y=None):   # `y` no se usa: lo exige la interfaz de scikit-learn
        compras_previas = filtrar_validas(transacciones)
        compras_previas = compras_previas[compras_previas["created_at"] < self.corte]
        pedidos_por_cliente = compras_previas.groupby("customer_id")["increment_id"].nunique()
        self.perfil_ = pd.cut(pedidos_por_cliente, [0, 1, 4, np.inf], labels=self.PERFILES)  # 1 | 2-4 | 5+
        ultima_compra = compras_previas.groupby("customer_id")["created_at"].max()
        self.recencia_ = (self.corte - ultima_compra).dt.days
        return self

    def transform(self, transacciones):
        compras = filtrar_validas(transacciones)
        compras = compras.assign(perfil_corte=compras["customer_id"].map(self.perfil_),
                                 recencia_corte=compras["customer_id"].map(self.recencia_))
        return compras[compras["perfil_corte"].isin(self.PERFILES[1:])].copy()


def agrupador_variantes(skus: set[str]) -> Callable[[str], str]:
    """Devuelve una función que lleva cada SKU a su producto base.

    Quita el talle (-S, -XL...) y el sufijo numérico de recarga (-1, -2...),
    este último solo si el SKU base existe en `skus` (si no, es parte del nombre).
    """
    def producto_base(sku: str) -> str:
        sin_talle = PATRON_TALLE.sub("", sku)
        sin_sufijo = re.sub(r"-\d+$", "", sin_talle)
        return sin_sufijo if sin_sufijo in skus else sin_talle
    return producto_base


def marca(sku: str) -> str:
    """Infiere la marca del SKU (el dataset no trae nombre ni marca de los productos)."""
    sku_codigo = PATRON_SKU_CODIGO.match(sku)
    if sku_codigo:                                # código: el prefijo (MATSAM ≈ Mobiles & Tablets + Samsung)
        return sku_codigo.group(1).lower()
    if "_" in sku:                                # kcc_krone deal, MEGUIAR_G12711, Nimcos_...
        return re.sub(r"[^a-z0-9]", "", sku.split("_")[0].lower()) or "sin_marca"
    palabras = re.findall(r"[A-Za-z]{3,}", sku)   # Infinix Hot 4-Black -> infinix
    return palabras[0].lower() if palabras else "sin_marca"


def descripcion(producto: str, nombre_marca: str, categoria: str, rango_precio: str) -> str:
    """Texto que describe un producto para el modelo de contenido (TF-IDF)."""
    nombre = PATRON_SKU_CODIGO.sub("", producto)  # el identificador de los códigos no aporta
    palabras = [palabra.lower() for palabra in re.findall(r"[A-Za-z]{3,}", nombre)]
    token_categoria = "cat_" + re.sub(r"[^a-z]+", "_", categoria.lower()).strip("_")
    return " ".join([f"marca_{nombre_marca}", *palabras, token_categoria, rango_precio])


@dataclass
class Particion:
    """Resultado de `particionar`: compras con perfil al corte y su split temporal."""
    corte: pd.Timestamp
    compras: pd.DataFrame          # compras válidas de intermedios y altos, con columna `producto`
    train: pd.DataFrame            # intermedios y altos antes del corte: entrenan
    test: pd.DataFrame             # intermedios después del corte: se evalúa
    feature_engineering: FeatureEngineeringClientes
    producto_base: Callable[[str], str]


def particionar(transacciones: pd.DataFrame, corte: pd.Timestamp) -> Particion:
    """Perfil al corte, unificación de variantes y split temporal train/test.

    Las variantes se unifican con los SKUs vendidos antes del corte: que un producto
    base aparezca recién después no debe cambiar cómo se agrupa el entrenamiento.
    """
    feature_engineering = FeatureEngineeringClientes(corte=corte)
    compras = feature_engineering.fit_transform(transacciones)
    es_anterior = compras["created_at"] < corte
    producto_base = agrupador_variantes(set(compras.loc[es_anterior, "sku"]))
    compras["producto"] = compras["sku"].map(producto_base)

    train = compras[es_anterior]
    test = compras[~es_anterior & (compras["perfil_corte"] == "Perfil intermedio")]
    return Particion(corte, compras, train, test, feature_engineering, producto_base)


def linea_base_negocio(transacciones: pd.DataFrame, feature_engineering: FeatureEngineeringClientes) -> dict:
    """Qué pasó con los intermedios al corte, sin recomendador: % que volvió a comprar
    después del corte y % que llegó a alto perfil (5 o más pedidos)."""
    validas = filtrar_validas(transacciones)
    perfil = feature_engineering.perfil_
    intermedios = perfil[perfil == "Perfil intermedio"].index
    compras_intermedios = validas[validas["customer_id"].isin(intermedios)]
    pedidos_totales = compras_intermedios.groupby("customer_id")["increment_id"].nunique()
    posteriores = compras_intermedios["created_at"] >= feature_engineering.corte
    volvieron = compras_intermedios.loc[posteriores, "customer_id"].nunique()
    return {
        "intermedios_al_corte": len(intermedios),
        "tasa_recompra": volvieron / len(intermedios),
        "tasa_paso_a_alto": (pedidos_totales >= 5).mean(),
    }


# --------------------------------------------------------------------------
# Recomendador
# --------------------------------------------------------------------------

class Recomendador(BaseEstimator):
    """Entrena los seis modelos y genera listas de recomendación.

    Parámetros:
        k                   largo de la lista de recomendaciones
        alfa                peso del colaborativo frente al contenido en el híbrido
        beta                peso del híbrido frente a la popularidad por categoría en el modelo final
        min_compradores_cf  el colaborativo solo opina sobre productos con al menos estos compradores
        dias_activo         un producto es recomendable si tuvo ventas en estos días previos al corte

    Reglas de la lista: solo productos activos y nunca lo que el cliente ya compró.
    Los productos inactivos sí se usan para aprender similitudes.

    Atributos que crea `fit` (terminan en `_`, convención de scikit-learn):
        catalogo_                  una fila por producto: categoría, precio, marca, popularidad...
        matriz_compras_            clientes × productos, 1 si el cliente compró el producto
        vectores_colaborativo_     una fila por producto: qué clientes lo compraron (largo 1)
        vectores_contenido_        una fila por producto: TF-IDF de su descripción
        compradores_               compradores de cada producto en train
        compradores_recientes_     compradores de cada producto en los `dias_activo` previos al corte
        es_activo_                 True si el producto tuvo ventas en los `dias_activo` previos
    """

    def __init__(self, k=10, alfa=0.5, beta=0.5, min_compradores_cf=5, dias_activo=90):
        self.k = k
        self.alfa = alfa
        self.beta = beta
        self.min_compradores_cf = min_compradores_cf
        self.dias_activo = dias_activo

    def __getstate__(self):
        """Al guardar el modelo (pickle) no se incluye el agrupador de variantes en caché:
        es una función interna que no se puede guardar y se vuelve a armar al usarlo."""
        estado = super().__getstate__()
        estado.pop("_producto_base", None)
        return estado

    def _validar_parametros(self):
        """Falla temprano si un parámetro no tiene sentido (por ejemplo, un error de tipeo en el grid)."""
        for nombre in ("alfa", "beta"):
            valor = getattr(self, nombre)
            if not 0 <= valor <= 1:
                raise ValueError(f"{nombre} debe estar entre 0 y 1 (es un peso); se recibió {valor}.")
        for nombre in ("k", "min_compradores_cf", "dias_activo"):
            valor = getattr(self, nombre)
            if not (isinstance(valor, (int, np.integer)) and valor >= 1):
                raise ValueError(f"{nombre} debe ser un entero mayor o igual a 1; se recibió {valor!r}.")

    # ---------- entrenamiento ----------

    def fit(self, train: pd.DataFrame, validas: pd.DataFrame, corte: pd.Timestamp,
            producto_base: Callable[[str], str]) -> "Recomendador":
        """Construye catálogo, matriz de compras y los modelos colaborativo y de contenido.

        `train`: compras de quienes entrenan (antes del corte, con columna `producto`).
        `validas`: TODAS las compras válidas (incluye bajo perfil): solo se usan para la
        popularidad de los días previos al corte, como propone el EDA.
        """
        self._validar_parametros()
        self.corte_ = corte

        # Catálogo: todo producto con compras en train (el contenido puede recomendar productos poco vendidos)
        catalogo = (
            train.groupby("producto")
            .agg(categoria=("category_name_1", lambda categorias: categorias.mode().iloc[0]),
                 precio=("price", "median"),
                 compradores=("customer_id", "nunique"))
            .reset_index()
        )
        catalogo["marca"] = catalogo["producto"].map(marca)

        # Popularidad reciente con todas las compras válidas previas al corte
        inicio_ventana = corte - pd.Timedelta(days=self.dias_activo)
        compras_recientes = validas[validas["created_at"].between(inicio_ventana, corte, inclusive="left")]
        compradores_recientes = (compras_recientes
                                 .assign(producto=compras_recientes["sku"].map(producto_base))
                                 .groupby("producto")["customer_id"].nunique())
        catalogo["compradores_90d"] = catalogo["producto"].map(compradores_recientes).fillna(0)
        catalogo["activo_90d"] = catalogo["compradores_90d"] > 0
        if not catalogo["activo_90d"].any():
            raise ValueError(f"Ningún producto tuvo ventas en los {self.dias_activo} días previos "
                             f"al corte ({corte:%Y-%m-%d}): no hay nada que recomendar.")

        # Matriz de compras: 1 si el cliente compró el producto antes del corte
        self.posicion_producto_ = pd.Series(catalogo.index, index=catalogo["producto"])
        cliente_producto = train[["customer_id", "producto"]].drop_duplicates()
        clientes = np.sort(cliente_producto["customer_id"].unique())
        self.posicion_cliente_ = pd.Series(np.arange(len(clientes)), index=clientes)
        filas = self.posicion_cliente_[cliente_producto["customer_id"]]
        columnas = self.posicion_producto_[cliente_producto["producto"]]
        self.matriz_compras_ = sparse.csr_matrix(
            (np.ones(len(cliente_producto)), (filas, columnas)),
            shape=(len(clientes), len(catalogo)),
        )

        # Vectores por producto que usan los modelos
        self.compradores_ = catalogo["compradores"].to_numpy(dtype=float)
        self.compradores_recientes_ = catalogo["compradores_90d"].to_numpy(dtype=float)
        self.es_activo_ = catalogo["activo_90d"].to_numpy()
        self.marcas_ = catalogo["marca"].to_numpy()
        self.categoria_producto_, self.categorias_ = pd.factorize(catalogo["categoria"].to_numpy())

        # Colaborativo: fila por producto normalizada a largo 1 (0 si tiene pocos compradores)
        tiene_compradores_suficientes = self.compradores_ >= self.min_compradores_cf
        self.vectores_colaborativo_ = (sparse.diags(tiene_compradores_suficientes.astype(float))
                                       @ normalize(self.matriz_compras_.T.tocsr()))

        # Contenido: TF-IDF de la descripción del producto
        catalogo["rango_precio"] = pd.qcut(
            catalogo["precio"], 5, labels=[f"precio_q{i}" for i in range(1, 6)]).astype(str)
        catalogo["descripcion"] = [
            descripcion(producto, nombre_marca, categoria, rango_precio)
            for producto, nombre_marca, categoria, rango_precio in
            catalogo[["producto", "marca", "categoria", "rango_precio"]].itertuples(index=False)
        ]
        tfidf = TfidfVectorizer(token_pattern=r"[a-z0-9_]{3,}", min_df=2)
        self.vectores_contenido_ = tfidf.fit_transform(catalogo["descripcion"])

        self.catalogo_ = catalogo
        return self

    # ---------- puntajes por modelo ----------
    # Cada método recibe `idx_comprados` (lo que el cliente compró antes del corte)
    # y devuelve un puntaje por producto del catálogo.

    def idx_comprados_de(self, cliente) -> np.ndarray:
        """Posiciones en el catálogo de lo que el cliente compró antes del corte.

        Acepta el id como número o como texto ("25546", como llega desde un formulario).
        """
        if isinstance(cliente, str) and cliente.strip().isdecimal():
            cliente = int(cliente)
        if cliente not in self.posicion_cliente_.index:
            raise KeyError(f"El cliente {cliente} no tiene compras de entrenamiento (cold start).")
        return self.matriz_compras_[self.posicion_cliente_[cliente]].indices

    def puntajes_colaborativo(self, idx_comprados):
        """Suma de similitudes coseno con lo que el cliente ya compró."""
        comprados = self.vectores_colaborativo_[idx_comprados]
        return np.asarray((comprados @ self.vectores_colaborativo_.T).sum(axis=0)).ravel()

    def puntajes_contenido(self, idx_comprados):
        """Coseno entre cada producto y el perfil del cliente (promedio de lo que compró)."""
        perfil_cliente = normalize(np.asarray(self.vectores_contenido_[idx_comprados].mean(axis=0)))
        return np.asarray(self.vectores_contenido_ @ perfil_cliente.T).ravel()

    @staticmethod
    def escala_0_1(puntajes, idx_comprados):
        """Lleva los puntajes a 0-1 sin contar lo ya comprado (que nunca se recomienda)."""
        candidatos = np.delete(puntajes, idx_comprados)
        rango = candidatos.max() - candidatos.min()
        return (puntajes - candidatos.min()) / rango if rango > 0 else np.zeros_like(puntajes)

    def puntajes_hibrido(self, idx_comprados):
        colaborativo = self.escala_0_1(self.puntajes_colaborativo(idx_comprados), idx_comprados)
        contenido = self.escala_0_1(self.puntajes_contenido(idx_comprados), idx_comprados)
        return self.alfa * colaborativo + (1 - self.alfa) * contenido

    def puntajes_popularidad(self, _idx_comprados):
        """Popularidad reciente, igual para todos los clientes (no usa el historial;
        recibe el argumento solo para tener la misma interfaz que los otros modelos)."""
        return self.compradores_recientes_.copy()

    def puntajes_popularidad_categoria(self, idx_comprados):
        """Popularidad reciente ponderada por el perfil de categorías del cliente.

        El perfil es la proporción de PRODUCTOS DISTINTOS que compró en cada categoría
        (no de compras: comprar 3 veces el mismo producto cuenta 1). Es parecido a
        `share_cat_*` del EDA, pero calculado solo con lo comprado antes del corte."""
        compras_por_categoria = np.bincount(self.categoria_producto_[idx_comprados],
                                            minlength=len(self.categorias_))
        proporcion_categoria = compras_por_categoria / len(idx_comprados)
        popularidad = self.compradores_recientes_ / self.compradores_recientes_.max()
        return proporcion_categoria[self.categoria_producto_] * popularidad

    def puntajes_final(self, idx_comprados):
        hibrido = self.escala_0_1(self.puntajes_hibrido(idx_comprados), idx_comprados)
        popularidad = self.escala_0_1(self.puntajes_popularidad_categoria(idx_comprados), idx_comprados)
        return self.beta * hibrido + (1 - self.beta) * popularidad

    def puntajes(self, idx_comprados, modelo: str = MODELO_FINAL) -> np.ndarray:
        """Puntaje de cada producto del catálogo según `modelo`."""
        puntaje_por_modelo = {
            "Popularidad 90 d": self.puntajes_popularidad,
            "Popularidad 90 d por categoría": self.puntajes_popularidad_categoria,
            "Colaborativo": self.puntajes_colaborativo,
            "Contenido": self.puntajes_contenido,
            "Híbrido": self.puntajes_hibrido,
            "Híbrido + popularidad": self.puntajes_final,
        }
        if modelo not in puntaje_por_modelo:
            raise ValueError(f"Modelo desconocido: {modelo}. Opciones: {MODELOS}")
        return puntaje_por_modelo[modelo](idx_comprados)

    # ---------- lista de recomendaciones ----------

    def top_k(self, puntajes, idx_comprados, k=None) -> np.ndarray:
        """Posiciones de los k productos de mayor puntaje, activos y no comprados.

        Orden: mayor puntaje; a igual puntaje, el más vendido; a igual ventas, el
        primero del catálogo (orden alfabético). Así la lista es la misma en
        cualquier computadora. Si hay menos de k candidatos, la lista es más corta.
        """
        k = self.k if k is None else k
        puntajes = np.where(self.es_activo_, puntajes, -np.inf)   # solo productos activos
        puntajes[idx_comprados] = -np.inf                         # ni lo que ya compró
        posicion = np.arange(len(puntajes))
        # np.lexsort ordena por la ÚLTIMA clave y usa las anteriores para desempatar
        mejores = np.lexsort((posicion, -self.compradores_, -puntajes))[:k]
        return mejores[np.isfinite(puntajes[mejores])]

    def recomendar(self, cliente, modelo: str = MODELO_FINAL, k=None) -> pd.DataFrame:
        """Tabla con los productos recomendados al cliente, en orden, con su puntaje."""
        return self._tabla_recomendaciones(self.idx_comprados_de(cliente), modelo, k)

    # ---------- clientes nuevos (no estaban en el entrenamiento) ----------

    def idx_de_productos(self, productos) -> tuple[np.ndarray, list[str]]:
        """Posiciones en el catálogo de una lista de SKUs comprados por un cliente nuevo.

        Acepta SKUs con talle o sufijo (MATSAM...-XL se lleva a su producto base).
        Devuelve también los SKUs que el modelo no conoce (nunca los compró un cliente
        de entrenamiento): no aportan información para recomendar.
        """
        if getattr(self, "_producto_base", None) is None:   # se arma una vez y se reutiliza
            self._producto_base = agrupador_variantes(set(self.posicion_producto_.index))
        producto_base = self._producto_base
        idx, desconocidos = [], []
        for sku in productos:
            base = producto_base(str(sku).strip())
            if base in self.posicion_producto_.index:
                idx.append(self.posicion_producto_[base])
            else:
                desconocidos.append(str(sku).strip())
        return np.unique(np.asarray(idx, dtype=int)), desconocidos

    def recomendar_productos(self, productos, modelo: str = MODELO_FINAL, k=None) -> pd.DataFrame:
        """Recomendaciones para un cliente NUEVO a partir de lo que compró (lista de SKUs).

        No hace falta reentrenar: los modelos puntúan cada producto según su parecido
        con lo comprado, así que alcanza con saber qué compró el cliente.
        """
        idx_comprados, desconocidos = self.idx_de_productos(productos)
        if len(idx_comprados) == 0:
            raise KeyError(f"Ninguno de los productos está en el catálogo del modelo: {desconocidos}")
        return self._tabla_recomendaciones(idx_comprados, modelo, k)

    def _tabla_recomendaciones(self, idx_comprados, modelo: str, k) -> pd.DataFrame:
        puntajes = self.puntajes(idx_comprados, modelo)
        idx_recomendados = self.top_k(puntajes, idx_comprados, k)
        return (self.catalogo_.loc[idx_recomendados, ["producto", "marca", "categoria", "precio"]]
                .assign(puntaje=puntajes[idx_recomendados].round(3))
                .reset_index(drop=True))

    def historial(self, cliente) -> pd.DataFrame:
        """Productos que el cliente compró antes del corte."""
        return (self.catalogo_.loc[self.idx_comprados_de(cliente), ["producto", "marca", "categoria", "precio"]]
                .reset_index(drop=True))


# --------------------------------------------------------------------------
# Evaluación
# --------------------------------------------------------------------------

def productos_nuevos_por_cliente(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    """Lo que cada cliente compró después del corte y no había comprado antes.

    Quedan solo los clientes con al menos un producto nuevo: son los evaluables.
    """
    comprados_antes = train.groupby("customer_id")["producto"].agg(set)
    comprados_despues = test.groupby("customer_id")["producto"].agg(set)
    nuevos = {cliente: productos - comprados_antes.get(cliente, set())
              for cliente, productos in comprados_despues.items()}
    return {cliente: productos for cliente, productos in nuevos.items() if productos}


def ic_hit(hits: np.ndarray, n_boot: int = 1000, semilla: int = 0) -> tuple[float, float]:
    """Intervalo de confianza del 95 % de Hit@K por bootstrap sobre clientes."""
    rng = np.random.default_rng(semilla)
    medias = rng.choice(hits, size=(n_boot, len(hits))).mean(axis=1)
    return float(np.percentile(medias, 2.5)), float(np.percentile(medias, 97.5))


def evaluar(recomendador: Recomendador, train: pd.DataFrame, test: pd.DataFrame,
            modelos: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compara la lista de cada modelo con lo que el cliente compró después del corte.

    Cuenta TODO lo que compró, aunque no esté en el catálogo activo (no poder
    recomendarlo también es un fallo). Relevancia binaria.

    Devuelve:
        resultados   una fila por modelo; métricas en % (NDCG × 100) e IC 95 % de Hit
        por_cliente  una fila por cliente y modelo (para análisis por tramo o tests pareados)
    """
    modelos = modelos or MODELOS
    k = recomendador.k
    nuevos_por_cliente = productos_nuevos_por_cliente(train, test)
    peso_posicion = 1 / np.log2(np.arange(2, k + 2))   # descuento de NDCG: 1, 0,63, 0,5...
    posicion_producto = recomendador.posicion_producto_

    filas, idx_recomendados_por_modelo = [], {modelo: set() for modelo in modelos}
    for cliente, productos_nuevos in nuevos_por_cliente.items():
        idx_comprados = recomendador.idx_comprados_de(cliente)
        idx_relevantes = {posicion_producto[producto] for producto in productos_nuevos
                          if producto in posicion_producto.index}
        marcas_conocidas = set(recomendador.marcas_[idx_comprados])
        for modelo in modelos:
            puntajes = recomendador.puntajes(idx_comprados, modelo)
            idx_recomendados = recomendador.top_k(puntajes, idx_comprados)
            # La lista puede tener menos de k productos si no hay candidatos suficientes
            es_acierto = np.array([idx in idx_relevantes for idx in idx_recomendados], dtype=bool)
            es_marca_nueva = np.array([recomendador.marcas_[idx] not in marcas_conocidas
                                       for idx in idx_recomendados], dtype=bool)
            ndcg_ideal = peso_posicion[:min(len(productos_nuevos), k)].sum()
            filas.append({
                "cliente": cliente, "modelo": modelo,
                f"Hit@{k}": es_acierto.any(),
                f"NDCG@{k}": (es_acierto * peso_posicion[:len(es_acierto)]).sum() / ndcg_ideal,
                f"Precision@{k}": es_acierto.sum() / k,      # siempre sobre k (definición estándar)
                f"Recall@{k}": es_acierto.sum() / len(productos_nuevos),
                "Novedad": es_marca_nueva.mean() if len(es_marca_nueva) else np.nan,
            })
            idx_recomendados_por_modelo[modelo].update(idx_recomendados)
    por_cliente = pd.DataFrame(filas)

    resultados = por_cliente.drop(columns="cliente").groupby("modelo", sort=False).mean() * 100
    productos_activos = recomendador.es_activo_.sum()
    resultados["Cobertura"] = [len(idx_recomendados_por_modelo[modelo]) / productos_activos * 100
                               for modelo in resultados.index]
    intervalos = (por_cliente.groupby("modelo", sort=False)[f"Hit@{k}"]
                  .apply(lambda hits: ic_hit(hits.to_numpy(float))))
    resultados.insert(1, f"Hit@{k} IC inf", [inferior * 100 for inferior, _ in intervalos])
    resultados.insert(2, f"Hit@{k} IC sup", [superior * 100 for _, superior in intervalos])
    return resultados, por_cliente


def clientes_nuevos(recomendador: Recomendador, transacciones: pd.DataFrame) -> pd.DataFrame:
    """Clientes cuya PRIMERA compra válida es posterior al corte: el modelo nunca los vio.

    Una fila por cliente con 2 o más pedidos:
        skus_primer_pedido   lo que compró en su primer pedido (lo que se le da al modelo)
        productos_despues    productos de sus pedidos siguientes que no estaban en el primero
                             (contra eso se verifica la recomendación)
        fecha_primer_pedido
    Solo quedan los que tienen al menos un producto conocido por el modelo en el primer
    pedido y al menos un producto nuevo después.
    """
    recomendador.idx_de_productos([])                  # arma el agrupador de variantes una sola vez
    producto_base = recomendador._producto_base
    validas = filtrar_validas(transacciones)
    primera_compra = validas.groupby("customer_id")["created_at"].min()
    nuevos = primera_compra[primera_compra >= recomendador.corte_].index
    compras = (validas[validas["customer_id"].isin(nuevos)]
               .sort_values(["created_at", "increment_id"], kind="stable"))
    compras = compras.assign(producto=compras["sku"].map(producto_base))
    primer_pedido = compras.groupby("customer_id")["increment_id"].transform("first")
    en_primer_pedido = compras["increment_id"] == primer_pedido

    tabla = pd.DataFrame({
        "skus_primer_pedido": compras[en_primer_pedido].groupby("customer_id")["sku"].agg(list),
        "productos_primer_pedido": compras[en_primer_pedido].groupby("customer_id")["producto"].agg(set),
        "fecha_primer_pedido": compras[en_primer_pedido].groupby("customer_id")["created_at"].min(),
        "productos_despues": compras[~en_primer_pedido].groupby("customer_id")["producto"].agg(set),
    }).dropna(subset=["productos_despues"])
    tabla["productos_despues"] = [despues - antes for despues, antes in
                                  zip(tabla["productos_despues"], tabla["productos_primer_pedido"])]
    conocidos = np.array([len(recomendador.idx_de_productos(skus)[0]) > 0 for skus in tabla["skus_primer_pedido"]])
    tabla = tabla[conocidos & (tabla["productos_despues"].map(len) > 0)]
    return tabla.drop(columns="productos_primer_pedido")


def evaluar_clientes_nuevos(recomendador: Recomendador, transacciones: pd.DataFrame,
                            modelos: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Prueba con datos que el modelo nunca vio (ver `clientes_nuevos`).

    A cada cliente nuevo se le dan solo los productos de su primer pedido (como si
    recién se registrara) y se mira si la lista acierta algo de lo que compró después.

    Devuelve:
        resultados   una fila por modelo: Hit@K (%) con IC 95 % y clientes evaluados
        por_cliente  una fila por cliente y modelo
    """
    modelos = modelos or MODELOS
    k = recomendador.k
    filas = []
    for cliente, fila in clientes_nuevos(recomendador, transacciones).iterrows():
        idx_comprados, _ = recomendador.idx_de_productos(fila["skus_primer_pedido"])
        for modelo in modelos:
            idx_recomendados = recomendador.top_k(recomendador.puntajes(idx_comprados, modelo), idx_comprados)
            recomendados = set(recomendador.catalogo_["producto"].iloc[idx_recomendados])
            filas.append({"cliente": cliente, "modelo": modelo,
                          f"Hit@{k}": bool(recomendados & fila["productos_despues"])})
    por_cliente = pd.DataFrame(filas)
    agrupado = por_cliente.groupby("modelo", sort=False)[f"Hit@{k}"]
    resultados = agrupado.mean().to_frame() * 100
    intervalos = agrupado.apply(lambda hits: ic_hit(hits.to_numpy(float)))
    resultados[f"Hit@{k} IC inf"] = [inferior * 100 for inferior, _ in intervalos]
    resultados[f"Hit@{k} IC sup"] = [superior * 100 for _, superior in intervalos]
    resultados["clientes"] = agrupado.size()
    return resultados, por_cliente


def hit_por_recencia(por_cliente: pd.DataFrame, recencia: pd.Series,
                     modelos: list[str] | None = None) -> pd.DataFrame:
    """Hit@K (%) por tramo de días desde la última compra al corte."""
    modelos = modelos or ["Popularidad 90 d por categoría", "Híbrido", MODELO_FINAL]
    columna_hit = next(columna for columna in por_cliente.columns if columna.startswith("Hit@"))
    tramo = pd.cut(recencia, [-1, 30, 90, 180, np.inf], labels=["≤ 30 d", "31–90 d", "91–180 d", "> 180 d"])
    con_tramo = por_cliente.assign(recencia=por_cliente["cliente"].map(tramo))
    tabla = (con_tramo[con_tramo["modelo"].isin(modelos)]
             .pivot_table(index="recencia", columns="modelo", values=columna_hit, aggfunc="mean", observed=True)
             * 100)
    tabla.insert(0, "clientes evaluados", con_tramo.drop_duplicates("cliente")["recencia"].value_counts())
    return tabla

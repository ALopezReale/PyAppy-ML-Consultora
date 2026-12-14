"""Tests de src/recomendador.py.

Ejecutar desde la raíz del repo:
    pytest tests/test_recomendador.py
    pytest -m "not datos"   # solo los tests sintéticos (no necesitan el parquet)

1. Datos sintéticos: pocas compras armadas a mano para probar cada regla
   (sin fuga de información, variantes de producto, lista sin repetidos ni inactivos).
2. Regresión con datos reales (marca `datos`): el módulo reproduce el resultado
   del modelo final de notebooks/03_modelado.ipynb. Se saltea si falta el parquet.
"""

import pickle

import numpy as np
import pandas as pd
import pytest

from src import recomendador as r

CORTE = pd.Timestamp("2018-01-01")
PRECIOS = {f"P{i}": 10.0 * (i + 1) for i in range(10)}
CATEGORIAS = {f"P{i}": "Books" if i < 5 else "Soghaat" for i in range(10)}


def compra(cliente, pedido, sku, fecha, valida=True, interna=False):
    """Una fila de transacción con las columnas que usa el recomendador."""
    sku_base = sku.split("-")[0]
    return {"customer_id": cliente, "increment_id": str(pedido), "sku": sku,
            "created_at": pd.Timestamp(fecha), "es_compra_valida": valida,
            "cuenta_interna_probable": interna,
            "category_name_1": CATEGORIAS.get(sku_base, "Books"), "price": PRECIOS.get(sku_base, 10.0)}


@pytest.fixture
def transacciones():
    filas = [
        # cliente 1: 3 pedidos antes del corte (intermedio) y uno después
        compra(1, 101, "P0", "2017-11-01"), compra(1, 102, "P1", "2017-12-01"),
        compra(1, 103, "P5", "2017-12-15"), compra(1, 104, "P2", "2018-02-01"),
        # cliente 2: 2 pedidos antes (intermedio)
        compra(2, 201, "P0", "2017-11-10"), compra(2, 202, "P1", "2017-12-10"),
        compra(2, 202, "P2", "2017-12-10"), compra(2, 203, "P3", "2018-03-01"),
        # cliente 3: 5 pedidos antes (alto)
        *[compra(3, 300 + i, f"P{i}", "2017-12-20") for i in range(5)],
        compra(3, 306, "P6", "2017-12-20"),
        # cliente 4: 2 pedidos antes, compra P9 solo hace mucho (P9 queda inactivo)
        compra(4, 401, "P9", "2017-01-05"), compra(4, 402, "P4", "2017-12-05"),
        compra(4, 403, "P7", "2017-12-06"),
        # cliente 5: 1 pedido antes (bajo perfil) y 5 después → al corte sigue siendo bajo
        compra(5, 501, "P0", "2017-12-01"),
        *[compra(5, 510 + i, "P1", "2018-02-01") for i in range(5)],
        # cliente 6: una cancelada, una de cuenta interna y una válida → bajo perfil, no entra
        compra(6, 601, "P0", "2017-12-01", valida=False), compra(6, 602, "P1", "2017-12-02", interna=True),
        compra(6, 603, "P2", "2017-12-03"),
        # cliente 7: 2 pedidos con variantes de talle → mismo producto P8
        compra(7, 701, "P8-XL", "2017-12-01"), compra(7, 702, "P8-S", "2017-12-02"),
    ]
    return pd.DataFrame(filas)


@pytest.fixture
def entrenado(transacciones):
    particion = r.particionar(transacciones, CORTE)
    recomendador = r.Recomendador(k=3).fit(
        particion.train, r.filtrar_validas(transacciones), CORTE, particion.producto_base)
    return particion, recomendador


# ---------- feature engineering y split ----------

def test_perfil_al_corte_no_usa_el_futuro(transacciones):
    feature_engineering = r.FeatureEngineeringClientes(CORTE).fit(transacciones)
    assert feature_engineering.perfil_[1] == "Perfil intermedio"
    assert feature_engineering.perfil_[3] == "Alto perfil"
    assert feature_engineering.perfil_[5] == "Bajo perfil"   # sus 5 pedidos posteriores no cuentan


def test_recencia_al_corte(transacciones):
    feature_engineering = r.FeatureEngineeringClientes(CORTE).fit(transacciones)
    assert feature_engineering.recencia_[1] == (CORTE - pd.Timestamp("2017-12-15")).days


def test_excluye_bajo_perfil_canceladas_e_internas(transacciones):
    compras = r.particionar(transacciones, CORTE).compras
    assert set(compras["customer_id"]) == {1, 2, 3, 4, 7}
    assert compras["es_compra_valida"].all()
    assert not compras["cuenta_interna_probable"].any()


def test_split_temporal(transacciones):
    particion = r.particionar(transacciones, CORTE)
    assert (particion.train["created_at"] < CORTE).all()
    assert (particion.test["created_at"] >= CORTE).all()
    assert (particion.test["perfil_corte"] == "Perfil intermedio").all()


def test_variantes_sin_usar_el_futuro(transacciones):
    # "Q-1" se vende antes del corte y su base "Q" recién después:
    # en el entrenamiento "Q-1" no debe unificarse con "Q" por una venta futura.
    extra = pd.DataFrame([compra(1, 105, "Q-1", "2017-12-20"), compra(1, 106, "Q", "2018-02-10")])
    particion = r.particionar(pd.concat([transacciones, extra], ignore_index=True), CORTE)
    assert "Q-1" in set(particion.train["producto"])


def test_agrupador_variantes():
    producto_base = r.agrupador_variantes({"REMERA", "RECARGA", "IPHONE-7"})
    assert producto_base("REMERA-XL") == "REMERA"
    assert producto_base("remera-s") == "remera"        # talle sin importar mayúsculas
    assert producto_base("RECARGA-1") == "RECARGA"      # el SKU base existe → es una variante
    assert producto_base("IPHONE-7") == "IPHONE-7"      # 'IPHONE' no existe → el número es parte del nombre


@pytest.mark.parametrize("sku, marca_esperada", [
    ("MATSAM59DB75ADB2F80", "matsam"),
    ("kcc_krone deal", "kcc"),
    ("Infinix Hot 4-Black", "infinix"),
    ("12-34", "sin_marca"),
])
def test_marca(sku, marca_esperada):
    assert r.marca(sku) == marca_esperada


# ---------- recomendador ----------

def test_lista_sin_comprados(entrenado):
    _, recomendador = entrenado
    for cliente in (1, 2, 3, 4, 7):
        for modelo in r.MODELOS:
            lista = recomendador.recomendar(cliente, modelo=modelo)
            assert len(lista) == 3
            assert lista["producto"].is_unique
            assert not set(lista["producto"]) & set(recomendador.historial(cliente)["producto"])


def test_lista_sin_inactivos(entrenado):
    # P9 solo se vendió en enero de 2017: está en el catálogo pero no es recomendable.
    # Se prueba con el cliente 1, que NO compró P9 (si no, quedaría afuera por "ya comprado").
    _, recomendador = entrenado
    assert "P9" in set(recomendador.catalogo_["producto"])
    assert "P9" not in set(recomendador.historial(1)["producto"])
    for modelo in r.MODELOS:
        lista = recomendador.recomendar(1, modelo=modelo, k=20)
        assert "P9" not in set(lista["producto"])


def test_lista_corta_si_faltan_candidatos(entrenado):
    # 10 productos en el catálogo, 1 inactivo (P9) y 3 comprados por el cliente 1 → quedan 6
    _, recomendador = entrenado
    lista = recomendador.recomendar(1, k=50)
    assert len(lista) == 6
    assert np.isfinite(lista["puntaje"]).all()


def test_empates_por_regla_fija():
    # Puntajes todos iguales: decide la regla de desempate y no el algoritmo de ordenamiento.
    # Primero el más vendido; a igual ventas, el que está antes en el catálogo.
    # Con cientos de empates (como en los datos reales) un ordenamiento no estable los mezcla.
    n = 500
    recomendador = r.Recomendador(k=50)
    recomendador.compradores_ = np.ones(n)
    recomendador.compradores_[[1, 3]] = 3                 # los dos más vendidos
    recomendador.es_activo_ = np.ones(n, dtype=bool)
    lista = recomendador.top_k(np.zeros(n), idx_comprados=np.array([3]))
    assert list(lista) == [1, 0, 2, *range(4, 51)]


def test_desempate_no_tapa_diferencias_reales():
    # El producto 0 tiene un puntaje apenas mayor pero se vende mucho menos: igual va primero
    recomendador = r.Recomendador(k=2)
    recomendador.compradores_ = np.array([1., 1000.])
    recomendador.es_activo_ = np.ones(2, dtype=bool)
    lista = recomendador.top_k(np.array([0.5 + 1e-9, 0.5]), idx_comprados=np.array([], dtype=int))
    assert list(lista) == [0, 1]


def test_cliente_como_texto(entrenado):
    _, recomendador = entrenado
    assert recomendador.recomendar("1").equals(recomendador.recomendar(1))
    with pytest.raises(KeyError):          # "²" es dígito pero no número: no debe romper con ValueError
        recomendador.recomendar("²")


def test_sin_productos_activos(transacciones):
    particion = r.particionar(transacciones, CORTE)
    with pytest.raises(ValueError, match="Ningún producto"):
        r.Recomendador(dias_activo=1).fit(
            particion.train, r.filtrar_validas(transacciones), CORTE, particion.producto_base)


@pytest.mark.parametrize("parametros", [
    {"alfa": 1.5}, {"beta": -0.1}, {"k": 0}, {"k": 2.5}, {"dias_activo": 0}, {"min_compradores_cf": 0},
])
def test_parametros_invalidos(transacciones, parametros):
    particion = r.particionar(transacciones, CORTE)
    with pytest.raises(ValueError, match="debe"):
        r.Recomendador(**parametros).fit(
            particion.train, r.filtrar_validas(transacciones), CORTE, particion.producto_base)


def test_perfil_de_categorias_cuenta_productos_distintos(transacciones):
    # El cliente 2 compró 3 productos de Books; se agregan 3 compras repetidas de P5 (Soghaat).
    # Soghaat pesa 1 de 4 productos distintos (25 %), no 3 de 6 compras (50 %).
    repetidas = pd.DataFrame([compra(2, 290 + i, "P5", f"2017-12-1{i}") for i in range(3)])
    datos = pd.concat([transacciones, repetidas], ignore_index=True)
    particion = r.particionar(datos, CORTE)
    recomendador = r.Recomendador(k=3).fit(
        particion.train, r.filtrar_validas(datos), CORTE, particion.producto_base)
    puntajes = recomendador.puntajes_popularidad_categoria(recomendador.idx_comprados_de(2))
    popularidad = recomendador.compradores_recientes_ / recomendador.compradores_recientes_.max()
    es_soghaat = recomendador.categorias_[recomendador.categoria_producto_] == "Soghaat"
    assert np.allclose(puntajes[es_soghaat], 0.25 * popularidad[es_soghaat])


def test_variantes_unificadas(entrenado):
    _, recomendador = entrenado
    assert list(recomendador.historial(7)["producto"]) == ["P8"]


def test_cliente_sin_historial(entrenado):
    _, recomendador = entrenado
    with pytest.raises(KeyError, match="cold start"):
        recomendador.recomendar(999)


def test_modelo_desconocido(entrenado):
    _, recomendador = entrenado
    with pytest.raises(ValueError):
        recomendador.recomendar(1, modelo="Inventado")


def test_puntajes_combinados_en_0_1(entrenado):
    _, recomendador = entrenado
    idx_comprados = recomendador.idx_comprados_de(1)
    for puntajes in (recomendador.puntajes_hibrido(idx_comprados),
                     recomendador.puntajes_final(idx_comprados)):
        candidatos = np.delete(puntajes, idx_comprados)
        assert candidatos.min() >= 0 and candidatos.max() <= 1 + 1e-9


# ---------- evaluación ----------

def test_productos_nuevos_por_cliente(entrenado):
    particion, _ = entrenado
    nuevos = r.productos_nuevos_por_cliente(particion.train, particion.test)
    assert nuevos == {1: {"P2"}, 2: {"P3"}}      # al cliente 2 se le saca P2: ya lo había comprado


def test_evaluar_metricas_en_rango(entrenado):
    particion, recomendador = entrenado
    resultados, por_cliente = r.evaluar(recomendador, particion.train, particion.test)
    assert list(resultados.index) == r.MODELOS
    assert por_cliente["cliente"].nunique() == 2
    assert ((resultados >= 0) & (resultados <= 100)).all().all()


def test_evaluar_con_listas_cortas(transacciones):
    # k = 50 y solo quedan 6-7 candidatos por cliente: las métricas se calculan igual
    particion = r.particionar(transacciones, CORTE)
    recomendador = r.Recomendador(k=50).fit(
        particion.train, r.filtrar_validas(transacciones), CORTE, particion.producto_base)
    resultados, _ = r.evaluar(recomendador, particion.train, particion.test)
    assert resultados.notna().all().all()
    # Con todos los candidatos en la lista, todo producto nuevo y activo es un acierto
    assert resultados.loc[r.MODELO_FINAL, "Hit@50"] == 100


def test_ic_hit():
    assert r.ic_hit(np.ones(50)) == (1.0, 1.0)
    inferior, superior = r.ic_hit(np.r_[np.ones(10), np.zeros(90)])
    assert inferior < 0.10 < superior


# ---------- clientes nuevos (no estaban en el entrenamiento) ----------

def test_recomendar_productos_igual_que_cliente_con_mismas_compras(entrenado):
    # Un cliente nuevo que compró lo mismo que el cliente 1 recibe la misma lista
    _, recomendador = entrenado
    compras_cliente_1 = list(recomendador.historial(1)["producto"])
    for modelo in r.MODELOS:
        pd.testing.assert_frame_equal(recomendador.recomendar_productos(compras_cliente_1, modelo=modelo),
                                      recomendador.recomendar(1, modelo=modelo))


def test_recomendar_productos_unifica_talles_y_avisa_desconocidos(entrenado):
    _, recomendador = entrenado
    idx, desconocidos = recomendador.idx_de_productos(["P8-M", "P8-XL", "NO-EXISTE"])
    assert list(recomendador.catalogo_["producto"].iloc[idx]) == ["P8"]    # dos talles, un producto
    assert desconocidos == ["NO-EXISTE"]
    lista = recomendador.recomendar_productos(["P8-M", "NO-EXISTE"])
    assert "P8" not in set(lista["producto"])                              # no recomienda lo ya comprado


def test_recomendar_productos_sin_ninguno_conocido(entrenado):
    _, recomendador = entrenado
    with pytest.raises(KeyError, match="catálogo"):
        recomendador.recomendar_productos(["NO-EXISTE"])


def test_modelo_se_guarda_despues_de_usar_clientes_nuevos(entrenado):
    # El agrupador de variantes queda en caché, pero no debe impedir guardar el modelo
    _, recomendador = entrenado
    recomendador.idx_de_productos(["P1"])
    copia = pickle.loads(pickle.dumps(recomendador))
    pd.testing.assert_frame_equal(copia.recomendar_productos(["P1"]), recomendador.recomendar_productos(["P1"]))


def test_clientes_nuevos_y_su_evaluacion(transacciones):
    # Cliente 8: primera compra DESPUÉS del corte (P1) y una segunda compra (P2)
    extra = pd.DataFrame([compra(8, 801, "P1", "2018-02-01"), compra(8, 802, "P2", "2018-03-01")])
    datos = pd.concat([transacciones, extra], ignore_index=True)
    particion = r.particionar(datos, CORTE)
    recomendador = r.Recomendador(k=3).fit(
        particion.train, r.filtrar_validas(datos), CORTE, particion.producto_base)

    nuevos = r.clientes_nuevos(recomendador, datos)
    assert list(nuevos.index) == [8]          # el 5 ya había comprado antes del corte: no es nuevo
    assert nuevos.loc[8, "skus_primer_pedido"] == ["P1"]
    assert nuevos.loc[8, "productos_despues"] == {"P2"}

    resultados, por_cliente = r.evaluar_clientes_nuevos(recomendador, datos)
    assert set(por_cliente["modelo"]) == set(r.MODELOS)
    assert (resultados["clientes"] == 1).all()
    acierta = "P2" in set(recomendador.recomendar_productos(["P1"])["producto"])
    assert resultados.loc[r.MODELO_FINAL, "Hit@3"] == (100.0 if acierta else 0.0)


# ---------- regresión con los datos reales ----------

@pytest.mark.datos
def test_reproduce_resultados_del_notebook():
    if not r.RUTA_DATOS.exists():
        pytest.skip("Falta data/processed/transacciones_sin_distribuidores.parquet")
    transacciones = r.cargar_datos()
    corte = r.fecha_corte(transacciones)
    particion = r.particionar(transacciones, corte)
    recomendador = r.Recomendador().fit(
        particion.train, r.filtrar_validas(transacciones), corte, particion.producto_base)
    resultados, por_cliente = r.evaluar(recomendador, particion.train, particion.test)

    assert corte == pd.Timestamp("2018-02-27")
    assert recomendador.matriz_compras_.shape == (20868, 27814)
    assert recomendador.es_activo_.sum() == 5578
    assert por_cliente["cliente"].nunique() == 1566
    assert resultados.loc[r.MODELO_FINAL, "Hit@10"] == pytest.approx(7.54, abs=0.05)
    assert resultados["Hit@10"].idxmax() == r.MODELO_FINAL

    linea_base = r.linea_base_negocio(transacciones, particion.feature_engineering)
    assert linea_base["tasa_recompra"] == pytest.approx(0.094, abs=0.001)
    assert linea_base["tasa_paso_a_alto"] == pytest.approx(0.040, abs=0.001)

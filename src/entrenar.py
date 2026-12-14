"""Pipeline reproducible de entrenamiento y evaluación, registrado en MLflow.

Ejecutar desde la raíz del repo, con el entorno activado:
    python -m src.entrenar

Después, para ver y comparar las corridas en el navegador:
    mlflow ui --backend-store-uri sqlite:///mlflow.db
    (y abrir http://127.0.0.1:5000)

Qué hace, en orden:
    1. Carga los datos y define dos cortes en el tiempo:
         - corte de validación: 60 % de las compras quedan antes
         - corte final:         80 % de las compras quedan antes
    2. VALIDACIÓN: entrena con lo anterior al 60 % y prueba combinaciones de α y β
       con lo que pasó entre el 60 % y el 80 %. Se quedan los pesos iguales (0,5 y 0,5)
       salvo que la mejor combinación les gane de forma clara (IC 95 % de la diferencia > 0).
       Nunca mira lo posterior al 80 %: así el test final no influye en la elección.
    3. TEST: entrena con lo anterior al 80 % (con el α y β elegidos) y evalúa los 6
       modelos con lo que pasó después. Ese es el resultado que se informa.
    4. Compara el modelo final contra cada uno de los otros, cliente por cliente
       (diferencia de Hit@10 con intervalo de confianza del 95 %).
    5. CLIENTES NUEVOS: prueba el modelo con clientes que compraron por primera vez
       después del corte (el modelo nunca los vio). Se le da solo su primer pedido y se
       mira si acierta lo que compraron después. Muestra que sirve con datos nuevos.
    6. Guarda todo en MLflow (parámetros, métricas, tablas y el modelo entrenado)
       y también en la carpeta reports/ para que lo use la app de Streamlit.

Mismos datos + mismo código = mismos números en cualquier computadora.
"""

from __future__ import annotations

import json
import pickle
from itertools import product
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from src import recomendador as r

# --------------------------------------------------------------------------
# Configuración
# --------------------------------------------------------------------------

CUANTIL_VALIDACION = 0.6
CUANTIL_TEST = 0.8
# Pesos a probar. α: colaborativo vs. contenido. β: híbrido vs. popularidad por categoría.
GRILLA_ALFA = [0.0, 0.25, 0.5, 0.75, 1.0]
GRILLA_BETA = [0.0, 0.25, 0.5, 0.75, 1.0]
# Punto de partida: pesos iguales. Solo se cambia si otra combinación le gana en validación
# de forma clara (IC 95 % de la diferencia por encima de 0). Si no, la diferencia es ruido
# y se prefiere lo simple, en vez de ajustar los pesos a la casualidad de un período.
PESOS_POR_DEFECTO = (0.5, 0.5)
K = 10

EXPERIMENTO = "recomendador-pyappy"
URI_MLFLOW = f"sqlite:///{(r.RAIZ / 'mlflow.db').as_posix()}"
CARPETA_REPORTES = r.RAIZ / "reports"
CARPETA_MODELOS = r.RAIZ / "models"


def nombre_metrica(columna: str) -> str:
    """MLflow no acepta '@' ni '%' en los nombres: 'Hit@10 IC inf' -> 'hit_at_10_ic_inf'."""
    return columna.lower().replace("@", "_at_").replace(" ", "_")


def metricas_de(fila: pd.Series) -> dict:
    return {nombre_metrica(columna): float(valor) for columna, valor in fila.items()}


def ic_diferencia(hits_a: pd.Series, hits_b: pd.Series,
                  n_boot: int = 1000, semilla: int = 0) -> tuple[float, float, float]:
    """Hit@K de A menos Hit@K de B, en puntos, sobre los MISMOS clientes, con IC 95 % (bootstrap).

    Es más justo que comparar los dos intervalos por separado: cada cliente se compara
    consigo mismo, así que la variación entre clientes no tapa la diferencia entre modelos.
    """
    diferencias = (hits_a - hits_b.reindex(hits_a.index)).to_numpy(dtype=float)
    rng = np.random.default_rng(semilla)
    medias = rng.choice(diferencias, size=(n_boot, len(diferencias))).mean(axis=1)
    return (diferencias.mean() * 100,
            np.percentile(medias, 2.5) * 100,
            np.percentile(medias, 97.5) * 100)


def hits_por_cliente(por_cliente: pd.DataFrame, modelo: str) -> pd.Series:
    """Serie cliente -> 1 si tuvo al menos un acierto con `modelo`, 0 si no."""
    columna_hit = next(c for c in por_cliente.columns if c.startswith("Hit@"))
    filas = por_cliente[por_cliente["modelo"] == modelo]
    return filas.set_index("cliente")[columna_hit].astype(float)


# --------------------------------------------------------------------------
# Pasos del pipeline
# --------------------------------------------------------------------------

def buscar_pesos(transacciones: pd.DataFrame, corte_test: pd.Timestamp) -> tuple[float, float, pd.DataFrame]:
    """Elige α y β con el corte de validación, sin mirar nada posterior al corte de test."""
    hasta_test = transacciones[transacciones["created_at"] < corte_test]
    corte_validacion = r.fecha_corte(transacciones, CUANTIL_VALIDACION)
    particion = r.particionar(hasta_test, corte_validacion)
    # α y β solo cambian cómo se combinan los puntajes, no lo que se aprende: se entrena una vez
    recomendador = r.Recomendador(k=K).fit(
        particion.train, r.filtrar_validas(hasta_test), corte_validacion, particion.producto_base)

    mlflow.log_params({"corte_validacion": f"{corte_validacion:%Y-%m-%d}",
                       "clientes_validacion": particion.test["customer_id"].nunique()})
    filas, hits = [], {}
    for alfa, beta in product(GRILLA_ALFA, GRILLA_BETA):
        recomendador.set_params(alfa=alfa, beta=beta)
        resultados, por_cliente = r.evaluar(recomendador, particion.train, particion.test, [r.MODELO_FINAL])
        hits[(alfa, beta)] = hits_por_cliente(por_cliente, r.MODELO_FINAL)
        fila = resultados.loc[r.MODELO_FINAL]
        with mlflow.start_run(run_name=f"validacion α={alfa} β={beta}", nested=True):
            mlflow.set_tag("etapa", "validacion")
            mlflow.log_params({"alfa": alfa, "beta": beta})
            mlflow.log_metrics(metricas_de(fila))
        filas.append({"alfa": alfa, "beta": beta, **fila.to_dict()})
        print(f"  α={alfa:<4} β={beta:<4} Hit@{K}={fila[f'Hit@{K}']:.2f} %  NDCG@{K}={fila[f'NDCG@{K}']:.2f}")

    grilla = pd.DataFrame(filas)
    # La mejor combinación: mayor Hit@K; si empatan, mayor NDCG@K
    mejor = grilla.sort_values([f"Hit@{K}", f"NDCG@{K}"], ascending=False).iloc[0]
    mejores_pesos = (float(mejor["alfa"]), float(mejor["beta"]))
    # ¿Le gana a los pesos iguales de forma clara, o es ruido?
    diferencia, inferior, superior = ic_diferencia(hits[mejores_pesos], hits[PESOS_POR_DEFECTO])
    gana_claro = inferior > 0
    elegidos = mejores_pesos if gana_claro else PESOS_POR_DEFECTO
    print(f"    Mejor en validación: α = {mejores_pesos[0]}, β = {mejores_pesos[1]}. "
          f"Contra pesos iguales: {diferencia:+.2f} puntos (IC 95 %: {inferior:+.2f} a {superior:+.2f}).")
    print("    " + ("Gana de forma clara: se usa." if gana_claro
                    else "No gana de forma clara: se quedan los pesos iguales."))
    mlflow.log_params({"mejor_alfa_validacion": mejores_pesos[0], "mejor_beta_validacion": mejores_pesos[1]})
    mlflow.log_metrics({"validacion_dif_vs_pesos_iguales": diferencia,
                        "validacion_dif_ic_inf": inferior, "validacion_dif_ic_sup": superior})
    return elegidos[0], elegidos[1], grilla


def evaluar_en_test(transacciones: pd.DataFrame, corte_test: pd.Timestamp, alfa: float, beta: float):
    """Entrena con lo anterior al corte final y evalúa los 6 modelos con lo posterior."""
    particion = r.particionar(transacciones, corte_test)
    recomendador = r.Recomendador(k=K, alfa=alfa, beta=beta).fit(
        particion.train, r.filtrar_validas(transacciones), corte_test, particion.producto_base)
    resultados, por_cliente = r.evaluar(recomendador, particion.train, particion.test)
    recencia = particion.feature_engineering.recencia_
    por_recencia = r.hit_por_recencia(por_cliente, recencia)
    linea_base = r.linea_base_negocio(transacciones, particion.feature_engineering)
    return particion, recomendador, resultados, por_cliente, por_recencia, linea_base


def main():
    mlflow.set_tracking_uri(URI_MLFLOW)
    mlflow.set_experiment(EXPERIMENTO)
    CARPETA_REPORTES.mkdir(exist_ok=True)
    CARPETA_MODELOS.mkdir(exist_ok=True)

    transacciones = r.cargar_datos()
    corte_test = r.fecha_corte(transacciones, CUANTIL_TEST)

    with mlflow.start_run(run_name="pipeline completo"):
        mlflow.log_params({"k": K, "cuantil_validacion": CUANTIL_VALIDACION,
                           "cuantil_test": CUANTIL_TEST, "corte_test": f"{corte_test:%Y-%m-%d}",
                           "filas_datos": len(transacciones)})

        print("1/4 Validación: búsqueda de α y β")
        alfa, beta, grilla = buscar_pesos(transacciones, corte_test)
        print(f"    Elegidos: α = {alfa}, β = {beta}")
        mlflow.log_params({"alfa_elegido": alfa, "beta_elegido": beta})
        grilla.to_csv(CARPETA_REPORTES / "grilla_validacion.csv", index=False)

        print("2/4 Test: los 6 modelos con el corte final")
        particion, recomendador, resultados, por_cliente, por_recencia, linea_base = \
            evaluar_en_test(transacciones, corte_test, alfa, beta)
        for modelo, fila in resultados.iterrows():
            with mlflow.start_run(run_name=f"test {modelo}", nested=True):
                mlflow.set_tag("etapa", "test")
                mlflow.set_tag("modelo", modelo)
                mlflow.log_params({"alfa": alfa, "beta": beta})
                mlflow.log_metrics(metricas_de(fila))
        # Las métricas del modelo final también en la corrida principal, para verlas de un vistazo
        mlflow.log_metrics(metricas_de(resultados.loc[r.MODELO_FINAL]))
        mlflow.log_metrics({f"linea_base_{clave}": float(valor) for clave, valor in linea_base.items()})
        mlflow.log_param("clientes_test", particion.test["customer_id"].nunique())

        print("3/4 Comparación pareada contra el modelo final")
        filas = []
        hits_final = hits_por_cliente(por_cliente, r.MODELO_FINAL)
        for modelo in r.MODELOS:
            if modelo == r.MODELO_FINAL:
                continue
            diferencia, inferior, superior = ic_diferencia(hits_final, hits_por_cliente(por_cliente, modelo))
            filas.append({"contra": modelo, "diferencia_hit": diferencia,
                          "ic_inf": inferior, "ic_sup": superior, "significativa": inferior > 0})
        pareada = pd.DataFrame(filas)

        print("4/4 Clientes nuevos (primera compra después del corte)")
        nuevos, _ = r.evaluar_clientes_nuevos(recomendador, transacciones)
        for modelo, fila in nuevos.iterrows():
            with mlflow.start_run(run_name=f"clientes nuevos {modelo}", nested=True):
                mlflow.set_tag("etapa", "clientes_nuevos")
                mlflow.set_tag("modelo", modelo)
                mlflow.log_metrics(metricas_de(fila))
        mlflow.log_metrics({f"nuevos_{nombre_metrica(columna)}": float(valor)
                            for columna, valor in nuevos.loc[r.MODELO_FINAL].items()})

        # Tablas para la app de Streamlit y el informe
        resultados.round(3).to_csv(CARPETA_REPORTES / "metricas_modelos.csv")
        por_recencia.round(2).to_csv(CARPETA_REPORTES / "hit_por_recencia.csv")
        pareada.round(2).to_csv(CARPETA_REPORTES / "comparacion_pareada.csv", index=False)
        nuevos.round(3).to_csv(CARPETA_REPORTES / "clientes_nuevos.csv")
        (CARPETA_REPORTES / "linea_base.json").write_text(json.dumps(linea_base, indent=2))
        mlflow.log_artifacts(str(CARPETA_REPORTES), artifact_path="reports")

        # Modelo entrenado: lo carga la app sin tener que reentrenar
        ruta_modelo = CARPETA_MODELOS / "recomendador.pkl"
        with open(ruta_modelo, "wb") as archivo:
            pickle.dump(recomendador, archivo)
        mlflow.log_artifact(str(ruta_modelo), artifact_path="modelo")

    pd.set_option("display.width", 160)
    print("\nResultados en test (%):")
    print(resultados.round(2).to_string())
    print("\nModelo final contra los demás (diferencia de Hit@10 en puntos, IC 95 %):")
    print(pareada.round(2).to_string(index=False))
    print("\nClientes nuevos, Hit@10 (%):")
    print(nuevos.round(2).to_string())
    print(f"\nListo. Para ver las corridas: mlflow ui --backend-store-uri {URI_MLFLOW}")


if __name__ == "__main__":
    main()

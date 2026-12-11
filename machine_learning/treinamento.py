import pandas as pd
import sqlite3
import joblib

from sklearn.model_selection import train_test_split

from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import accuracy_score

from machine_learning.engenharia_features import EngenhariaFeatures

class TreinadorIA:

    def __init__(self):

        self.db = sqlite3.connect(
            "database/trader.db"
        )

        self.features = EngenhariaFeatures()

    def treinar(self):

        # ===================================
        # CARREGAR DADOS
        # ===================================

        query = """

        SELECT *

        FROM operacoes

        """

        df = pd.read_sql(query, self.db)

        # ===================================
        # FEATURES
        # ===================================

        X = df[[

            'score',
            'fvg',
            'bos',
            'choch',
            'sweep',
            'cenario',
            'tendencia'

        ]]

        y = df['win']

        # ===================================
        # ENGENHARIA
        # ===================================

        X = self.features.transformar(X)

        # ===================================
        # TREINO TESTE
        # ===================================

        X_train, X_test, y_train, y_test = train_test_split(

            X,
            y,

            test_size=0.2,

            random_state=42

        )

        # ===================================
        # MODELO
        # ===================================

        modelo = RandomForestClassifier(

            n_estimators=200,

            max_depth=10,

            random_state=42

        )

        modelo.fit(

            X_train,
            y_train
        )

        # ===================================
        # TESTE
        # ===================================

        previsoes = modelo.predict(X_test)

        acc = accuracy_score(

            y_test,
            previsoes
        )

        print(f"Acurácia: {acc}")

        # ===================================
        # SALVAR MODELO
        # ===================================

        joblib.dump(

            modelo,

            "machine_learning/modelos/modelo_ia.pkl"

        )

        print("Modelo treinado")
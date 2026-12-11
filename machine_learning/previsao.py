import pandas as pd
import joblib

from machine_learning.engenharia_features import EngenhariaFeatures

class PrevisaoIA:

    def __init__(self):

        self.modelo = joblib.load(

            "machine_learning/modelos/modelo_ia.pkl"

        )

        self.features = EngenhariaFeatures()

    def prever(

        self,
        dados

    ):

        df = pd.DataFrame([dados])

        df = self.features.transformar(df)

        probabilidade = self.modelo.predict_proba(df)[0][1]

        return round(probabilidade * 100, 2)
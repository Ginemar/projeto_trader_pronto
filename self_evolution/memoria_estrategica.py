import sqlite3

class MemoriaEstrategica:

    def __init__(self):

        self.db = sqlite3.connect(
            "database/trader.db"
        )

    def carregar_resultados(self):

        query = """

        SELECT *

        FROM operacoes

        """

        import pandas as pd

        return pd.read_sql(query, self.db)
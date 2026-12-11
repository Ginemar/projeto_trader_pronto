import sqlite3

class BancoDados:

    def __init__(self):

        self.conn = sqlite3.connect(
            "database/trader.db"
        )

        self.cursor = self.conn.cursor()

        self.criar_tabelas()

    def criar_tabelas(self):

        # ==================================
        # TABELA OPERAÇÕES
        # ==================================

        self.cursor.execute("""

        CREATE TABLE IF NOT EXISTS operacoes (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            data TEXT,

            ativo TEXT,

            cenario TEXT,

            score REAL,

            tendencia TEXT,

            bos TEXT,

            choch TEXT,

            sweep TEXT,

            fvg INTEGER,

            entrada REAL,

            stop REAL,

            take_profit REAL,

            resultado REAL,

            win INTEGER

        )

        """)

        self.conn.commit()

    # ==================================
    # SALVAR OPERAÇÃO
    # ==================================

    def salvar_operacao(

        self,
        dados

    ):

        self.cursor.execute("""

        INSERT INTO operacoes (

            data,
            ativo,
            cenario,
            score,
            tendencia,
            bos,
            choch,
            sweep,
            fvg,
            entrada,
            stop,
            take_profit,
            resultado,
            win

        )

        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            dados['data'],
            dados['ativo'],
            dados['cenario'],
            dados['score'],
            dados['tendencia'],
            dados['bos'],
            dados['choch'],
            dados['sweep'],
            dados['fvg'],
            dados['entrada'],
            dados['stop'],
            dados['take_profit'],
            dados['resultado'],
            dados['win']

        ))

        self.conn.commit()
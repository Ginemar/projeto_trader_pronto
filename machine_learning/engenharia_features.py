import pandas as pd

class EngenhariaFeatures:

    def transformar(self, df):

        # ===================================
        # CONVERSÕES
        # ===================================

        df['bos'] = df['bos'].astype(str)

        df['choch'] = df['choch'].astype(str)

        df['sweep'] = df['sweep'].astype(str)

        df['cenario'] = df['cenario'].astype(str)

        # ===================================
        # ENCODING
        # ===================================

        df = pd.get_dummies(

            df,

            columns=[

                'bos',
                'choch',
                'sweep',
                'cenario',
                'tendencia'

            ]

        )

        return df
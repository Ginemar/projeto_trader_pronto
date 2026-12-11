class TendenciaInstitucional:

    def detectar(self, df):

        media_curta = df['close'].tail(20).mean()

        media_longa = df['close'].tail(50).mean()

        if media_curta > media_longa:
            return "ALTA"

        elif media_curta < media_longa:
            return "BAIXA"

        return "LATERAL"
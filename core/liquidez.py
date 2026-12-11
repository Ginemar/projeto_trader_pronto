import pandas as pd

class Liquidez:

    def detectar_pools(self, df):

        highs = df['high'].tail(50)

        lows = df['low'].tail(50)

        # ==========================
        # EQUAL HIGHS
        # ==========================

        equal_highs = 0

        for i in range(len(highs)-1):

            if abs(highs.iloc[i] - highs.iloc[i+1]) < 5:

                equal_highs += 1

        # ==========================
        # EQUAL LOWS
        # ==========================

        equal_lows = 0

        for i in range(len(lows)-1):

            if abs(lows.iloc[i] - lows.iloc[i+1]) < 5:

                equal_lows += 1

        return {

            "equal_highs": equal_highs,

            "equal_lows": equal_lows

        }

    # ==============================
    # STOP HUNT
    # ==============================

    def detectar_stop_hunt(self, df):

        ultimo = df.iloc[-1]

        penultimo = df.iloc[-2]

        # rompimento falso de topo

        if (

            ultimo['high'] > penultimo['high']

            and ultimo['close'] < penultimo['high']

        ):

            return "STOP_HUNT_TOP"

        # rompimento falso de fundo

        if (

            ultimo['low'] < penultimo['low']

            and ultimo['close'] > penultimo['low']

        ):

            return "STOP_HUNT_BOTTOM"

        return None

    # ==============================
    # INDUCEMENT (IID)
    # ==============================
    def detectar_inducement(self, df):
        """
        Detecta Inducement: Uma pequena quebra de estrutura interna que induz
        vendedores/compradores antes do movimento real.
        """
        if len(df) < 20: return None

        ultimos = df.tail(15)
        max_recente = ultimos['high'].max()
        min_recente = ultimos['low'].min()

        # Se o preço rompeu a máxima mas não fechou acima (Sweep de Inducement)
        if df['high'].iloc[-1] > max_recente and df['close'].iloc[-1] < max_recente:
            return "BEARISH_INDUCEMENT"
        if df['low'].iloc[-1] < min_recente and df['close'].iloc[-1] > min_recente:
            return "BULLISH_INDUCEMENT"

        return None

    # ==============================
    # FAIR VALUE GAP (FVG)
    # ==============================

    def detectar_fvg(self, df):
        """
        Detecta Fair Value Gaps nos últimos candles.
        Retorna uma lista de FVGs encontrados.
        """
        fvgs = []
        # Analisamos os últimos 10 candles para encontrar gaps não preenchidos
        if len(df) < 5:
            return fvgs

        for i in range(len(df) - 3, len(df) - 13, -1):
            if i < 1: break

            c1 = df.iloc[i-1] # Candle 1
            c2 = df.iloc[i]   # Candle 2 (o candle do gap)
            c3 = df.iloc[i+1] # Candle 3

            # FVG de Alta (Bullish FVG)
            # Mínima do candle 3 > Máxima do candle 1
            if c3['low'] > c1['high']:
                fvgs.append({
                    "tipo": "BULLISH",
                    "topo": c3['low'],
                    "fundo": c1['high'],
                    "candle_index": i
                })

            # FVG de Baixa (Bearish FVG)
            # Máxima do candle 3 < Mínima do candle 1
            elif c3['high'] < c1['low']:
                fvgs.append({
                    "tipo": "BEARISH",
                    "topo": c1['low'],
                    "fundo": c3['high'],
                    "candle_index": i
                })

        return fvgs

    # ==============================
    # ORDER BLOCKS (OB)
    # ==============================
    def detectar_order_blocks(self, df):
        obs = []
        if len(df) < 20: return obs

        for i in range(len(df) - 5, 5, -1):
            c_atual = df.iloc[i]
            c_prox = df.iloc[i+1]

            # Bullish OB (Bloco de Compra)
            # Uma vela de baixa seguida por uma vela de alta forte que rompe a máxima anterior
            if c_atual['close'] < c_atual['open'] and c_prox['close'] > c_atual['high']:
                if (c_prox['close'] - c_prox['open']) > (abs(c_atual['close'] - c_atual['open']) * 2):
                    obs.append({
                        "tipo": "BULLISH",
                        "topo": c_atual['high'],
                        "fundo": c_atual['low'],
                        "preco": c_atual['close']
                    })

            # Bearish OB (Bloco de Venda)
            elif c_atual['close'] > c_atual['open'] and c_prox['close'] < c_atual['low']:
                if (c_atual['close'] - c_atual['open']) > (abs(c_prox['close'] - c_prox['open']) * 2):
                    obs.append({
                        "tipo": "BEARISH",
                        "topo": c_atual['high'],
                        "fundo": c_atual['low'],
                        "preco": c_atual['close']
                    })
        return obs

    # ==============================
    # MANIPULAÇÃO SIMPLES
    # ==============================

    def manipulacao(self, df):

        ultimos = df.tail(20)

        pavios = 0

        for _, c in ultimos.iterrows():

            corpo = abs(c['close'] - c['open'])

            sombra = c['high'] - c['low']

            if sombra > corpo * 3:

                pavios += 1

        if pavios >= 6:

            return True

        return False
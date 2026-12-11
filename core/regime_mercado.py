import numpy as np
import pandas as pd

class RegimeMercado:

    def __init__(self):
        pass

    # ===================================
    # VOLATILIDADE
    # ===================================

    def calcular_atr(self, df, periodo=14):
        """Calcula o Average True Range (ATR) para stops e detecção de pernadas."""
        if len(df) < periodo + 1: return 100 # Valor padrão para WIN

        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())

        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)

        atr = true_range.rolling(periodo).mean()
        return atr.iloc[-1]

    def volatilidade(self, df):
        if len(df) < 30: return 50
        return np.std(df['close'].tail(30))

    # ===================================
    # DIREÇÃO (REFATORADO: SENSIBILIDADE ULTRA-RÁPIDA)
    # ===================================

    def direcao(self, df):
        """Detecta pernadas rápidas e tendências com sensibilidade adaptativa via ATR."""
        if df is None or len(df) < 30: return "LATERAL"

        preco_atual = df['close'].iloc[-1]
        atr = self.calcular_atr(df)

        # --- DETECÇÃO DE PERNADA (MOMENTUM ULTRA-RÁPIDO) ---
        # Analisa os últimos 3 e 7 minutos (Baseado em candles de M1)
        var_3min = preco_atual - df['close'].iloc[-3]
        var_7min = preco_atual - df['close'].iloc[-7]

        # Se o movimento em 3 min for > 1.2x o ATR, é uma pernada detectada na hora
        # O ATR serve como régua dinâmica para o que é um movimento "anormal"
        threshold_pernada = atr * 1.2

        if abs(var_3min) > threshold_pernada:
            return "TENDENCIA_ALTA_FORTE" if var_3min > 0 else "TENDENCIA_BAIXA_FORTE"

        # --- TENDÊNCIA DE CURTO/MÉDIO PRAZO ---
        media9 = df['close'].tail(9).mean()
        media21 = df['close'].tail(21).mean()
        diff = media9 - media21

        # Sensibilidade para movimentos de 7 minutos ou cruzamento de médias curtas
        if abs(var_7min) > atr * 1.5 or abs(diff) > atr * 0.5:
            return "TENDENCIA_ALTA_MEDIA" if var_7min > 0 else "TENDENCIA_BAIXA_MEDIA"

        return "LATERAL"

    # ===================================
    # COMPRESSÃO (MOLA COMPRIMIDA)
    # ===================================
    def compressao(self, df):
        """Detecta se o mercado está em um squeeze (mola comprimida)."""
        if len(df) < 20: return False

        std = df['close'].tail(20).std()
        vol_hist = df['close'].rolling(50).std().mean()

        if vol_hist == 0: return False

        # Se a volatilidade atual for menos de 60% da média recente, está comprimido
        return std < vol_hist * 0.6

    # ===================================
    # EXPLOSÃO (GATILHO DE SAÍDA DA LATERALIZAÇÃO)
    # ===================================
    def detectar_explosao(self, df):
        """Detecta o rompimento da inércia com volume institucional."""
        if len(df) < 5: return "NEUTRO"

        # Candle atual comparado com a média de tamanho dos últimos 10
        corpo_atual = abs(df['close'].iloc[-1] - df['open'].iloc[-1])
        corpo_medio = abs(df['close'] - df['open']).tail(10).mean()

        # Volume atual comparado com a média
        vol_atual = df['tick_volume'].iloc[-1]
        vol_medio = df['tick_volume'].tail(10).mean()

        # Se o candle atual for 1.8x maior que a média e volume 1.2x maior
        if corpo_atual > corpo_medio * 1.8 and vol_atual > vol_medio * 1.2:
            return "ALTA" if df['close'].iloc[-1] > df['open'].iloc[-1] else "BAIXA"

        return "NEUTRO"

    # ===================================
    # CAOS
    # ===================================
    def caos(self, df):
        if len(df) < 20: return False
        media = df['close'].tail(20).mean()
        cruzamentos = 0
        for i in range(len(df)-10, len(df)):
            if i < 1: continue
            if (df['close'].iloc[i-1] < media and df['close'].iloc[i] > media) or \
               (df['close'].iloc[i-1] > media and df['close'].iloc[i] < media):
                cruzamentos += 1
        return cruzamentos > 6

    # ===================================
    # REGIME FINAL (DETECTOR DE PERNADAS)
    # ===================================

    def detectar(self, df):
        dir_v = self.direcao(df)
        explosao = self.detectar_explosao(df)
        caos = self.caos(df)

        if caos:
            return {"regime": "CAOTICO", "operar": False, "direcao": "NEUTRO"}

        # Prioridade 1: Explosão de Volume/Preço (Pernada iniciando agora)
        # Este gatilho é o mais rápido para tirar a cegueira do robô
        if explosao != "NEUTRO":
            return {
                "regime": "EXPLOSAO",
                "operar": True,
                "direcao": "COMPRA" if explosao == "ALTA" else "VENDA"
            }

        # Prioridade 2: Tendência Confirmada (Pernada em andamento)
        if "TENDENCIA" in dir_v:
            return {
                "regime": dir_v,
                "operar": True,
                "direcao": "COMPRA" if "ALTA" in dir_v else "VENDA"
            }

        # Compressão (Alerta de possível rompimento em breve)
        if self.compressao(df):
            return {"regime": "COMPRESSAO", "operar": False, "direcao": "NEUTRO"}

        return {"regime": "LATERAL", "operar": False, "direcao": "NEUTRO"}

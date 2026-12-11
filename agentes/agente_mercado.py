import MetaTrader5 as mt5
import pandas as pd
from core.macro_analisador import MacroAnalisador
from core.microestrutura import Microestrutura

class AgenteMercado:
    def __init__(self):
        self.macro = MacroAnalisador()
        self.micro = Microestrutura()
        # Mapeamento de correlação (Ajuste conforme os símbolos da sua corretora)
        self.correlacoes = {
            "WIN": ["US500", "SP500", "USA500", "VIX", "VOL"],
            "WDO": ["DX", "DXY", "USDX", "USDOLLAR", "US10Y"], # Incluindo Tesouro Americano
            "BIT": ["BTCUSD", "BITCOIN", "BTC"]
        }

    def analisar(self, ativo):
        """
        Analisa o viés macro (Tendência do Dia) como prioridade absoluta.
        """
        vies = self.macro.obter_vies_macro(ativo)
        poc = self.macro.calcular_poc_dia(ativo)
        micro_data = self.micro.fluxo_agressao(ativo)

        # Sentiment Global e Correlação
        sentiment_global = self._obter_sentimento_global()
        correl_vies = self._analisar_correlacao(ativo)

        # Se houver tendência clara (COMPRA/VENDA), a confiança é alta
        confianca = 0.5
        if vies != "NEUTRO":
            confianca = 0.85
            # Bônus se a correlação internacional (S&P500) confirmar
            if vies == correl_vies:
                confianca = 1.0

            # Penaliza se houver pânico global (VIX alto) contra o Índice
            if sentiment_global == "RISK_OFF" and "WIN" in ativo and vies == "COMPRA":
                confianca = 0.4 # Invalida a tendência de alta se o mundo estiver caindo

        sinal = "NEUTRO"
        if "COMPRA" in vies: sinal = "COMPRA"
        elif "VENDA" in vies: sinal = "VENDA"

        return {
            "sinal": sinal,
            "confianca": round(min(confianca, 1.0), 2),
            "vies_macro": vies,
            "correlacao_global": correl_vies,
            "sentiment_global": sentiment_global,
            "poc": poc,
            "microestrutura": micro_data["status"],
            "agressao_compra": micro_data["buy_vol"],
            "agressao_venda": micro_data["sell_vol"]
        }

    def _obter_sentimento_global(self):
        """Analisa VIX para medir medo no mercado"""
        try:
            # Tenta encontrar o VIX na corretora
            for s in ["VIX", "VOL", "VIX.index"]:
                if mt5.symbol_select(s, True):
                    rates = mt5.copy_rates_from_pos(s, mt5.TIMEFRAME_M15, 0, 10)
                    if rates is not None:
                        df = pd.DataFrame(rates)
                        # Se VIX subiu mais de 2% nos últimos candles, é Risk-Off
                        if df['close'].iloc[-1] > df['close'].iloc[0] * 1.02:
                            return "RISK_OFF"
            return "NEUTRAL"
        except: return "NEUTRAL"

    def _analisar_correlacao(self, ativo):
        """Busca o viés do ativo correlacionado (Ex: S&P500 para WIN)"""
        prefixo = ativo[:3]
        simbolos_busca = self.correlacoes.get(prefixo, [])

        simbolo_correl = None
        for s in simbolos_busca:
            if mt5.symbol_select(s, True):
                simbolo_correl = s
                break

        if not simbolo_correl:
            return "NEUTRO"

        # Analisa a tendência de curto prazo (M15) do correlacionado
        rates = mt5.copy_rates_from_pos(simbolo_correl, mt5.TIMEFRAME_M15, 0, 20)
        if rates is None or len(rates) < 20:
            return "NEUTRO"

        df = pd.DataFrame(rates)
        ema = df['close'].ewm(span=20).mean().iloc[-1]
        preco = df['close'].iloc[-1]

        # Para o WDO (Dólar), a correlação com o DXY é direta (DXY sobe -> WDO sobe)
        # Para o WIN (Índice), a correlação com o SP500 é direta (SP500 sobe -> WIN sobe)
        if preco > ema * 1.001: return "COMPRA"
        if preco < ema * 0.999: return "VENDA"
        return "NEUTRO"

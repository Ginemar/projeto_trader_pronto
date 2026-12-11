import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect
from core.database import Database
from core.status import Status
from core.confluencia import MotorConfluencia

# LOGICA VENCEDORA DO WIN
def avaliar_win_vencedor(self, ia_res, contexto, liquidez, regime, micro, risco, vies_macro="NEUTRO", poc=None, preco_atual=0):
    if not risco['permitido']: return {"executar": False, "direcao": "NEUTRO", "score": 0}
    direcao_bias = "NEUTRO"
    reg_nome = regime.get('regime', "")
    if ("TENDENCIA_ALTA" in reg_nome or micro == "COMPRA_FORTE") and vies_macro != "VENDA":
        direcao_bias = "COMPRA"
    elif ("TENDENCIA_BAIXA" in reg_nome or micro == "VENDA_FORTE") and vies_macro != "COMPRA":
        direcao_bias = "VENDA"
    elif liquidez.get('stop_hunt') == "STOP_HUNT_BOTTOM" and vies_macro != "VENDA":
        direcao_bias = "COMPRA"
    elif liquidez.get('stop_hunt') == "STOP_HUNT_TOP" and vies_macro != "COMPRA":
        direcao_bias = "VENDA"
    if direcao_bias == "NEUTRO": return {"executar": False, "direcao": "NEUTRO", "score": 0}
    if reg_nome not in ["TENDENCIA_ALTA", "TENDENCIA_BAIXA"]:
        return {"executar": False, "direcao": "NEUTRO", "score": 0}
    score_ia = (ia_res.get('prob', 50) / 100)
    score_ctx = 0.5 if contexto.get('bos') or contexto.get('fvg') else 0
    score_liq = 1.0 if liquidez.get('stop_hunt') else 0.0
    score_reg = 1.0 if regime.get('operar') else 0.0
    score_final = (score_ia * 0.40) + (score_ctx * 0.20) + (score_liq * 0.20) + (score_reg * 0.20)
    return {"executar": score_final >= 0.65, "direcao": direcao_bias, "score": round(score_final, 3)}

# LOGICA VENCEDORA DO WDO
def avaliar_wdo_vencedor(self, ia_res, contexto, liquidez, regime, micro, risco, vies_macro="NEUTRO", poc=None, preco_atual=0):
    if not risco['permitido']: return {"executar": False, "direcao": "NEUTRO", "score": 0}
    prob = ia_res.get('prob', 50)
    direcao = "COMPRA" if prob > 60 else "VENDA" if prob < 40 else "NEUTRO"
    if direcao == "NEUTRO": return {"executar": False, "direcao": "NEUTRO", "score": 0}
    score_ia = (prob / 100)
    score_reg = 1.0 if regime.get('operar') else 0.5
    score_final = (score_ia * 0.70) + (score_reg * 0.30)
    return {"executar": score_final >= 0.50, "direcao": direcao, "score": round(score_final, 3)}

def rodar_backtest_dia(ativo, sl, tp, logic_func):
    connector = MT5Connect()
    if not connector.conectar(): return

    # 1. Identificar a última Sexta-Feira
    agora = datetime.now()
    offset = (agora.weekday() - 4) % 7
    if offset == 0: offset = 7 # Pega a anterior se hoje for sexta
    sexta_passada = agora - timedelta(days=offset)

    inicio = datetime(sexta_passada.year, sexta_passada.month, sexta_passada.day, 9, 0)
    fim = datetime(sexta_passada.year, sexta_passada.month, sexta_passada.day, 18, 0)

    print(f"\nBaixando dados de {ativo} para Sexta-Feira ({sexta_passada.strftime('%d/%m/%Y')})...")
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)

    if rates is None or len(rates) == 0:
        print(f"Erro ao baixar dados ou mercado fechado.")
        return

    df = pd.DataFrame(rates)
    print(f"Total carregado: {len(df)} candles.")

    MotorConfluencia.avaliar = logic_func
    engine = BacktestEngine(sl_pontos=sl, tp_pontos=tp)
    resultados = engine.executar(df)
    metricas = MetricasBacktest().calcular(resultados)

    print("\n" + "="*45)
    print(f"      RESULTADOS SEXTA-FEIRA: {ativo}")
    print("="*45)
    print(f"Total de Trades: {metricas['total_trades']}")
    print(f"Winrate:        {metricas['winrate']}%")
    print(f"Lucro Total:    {metricas['lucro']} pontos")
    print(f"Payoff:         {metricas['payoff']}")
    print(f"Max Drawdown:   {metricas['drawdown']} pontos")
    print("="*45)

if __name__ == "__main__":
    rodar_backtest_dia("WIN$", 150, 450, avaliar_win_vencedor)
    rodar_backtest_dia("WDO$", 5.0, 15.0, avaliar_wdo_vencedor)
    mt5.shutdown()

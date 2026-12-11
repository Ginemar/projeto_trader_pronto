import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import random
from core.backtest_manager import BacktestManager
from core.ativos import ContratoManager
from core.orquestrador import OrquestradorGlobal
from machine_learning.modelo_ia import TradingIA

class BacktestDirecionalUnico(BacktestManager):
    def executar_simulacao_direcional(self, ativo_nome, data_str):
        if not mt5.initialize(): return {"error": "MT5 não iniciado"}
        if self.ia is None: self.ia = TradingIA()
        if self.orquestrador is None: self.orquestrador = OrquestradorGlobal()

        ativo = "WIN$"
        inicio = datetime.strptime(data_str, '%Y-%m-%d')
        fim = inicio + timedelta(days=1)

        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None or len(rates) == 0: return {"error": "Sem dados"}

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df_operacional = df.set_index('time').between_time('09:15', '17:30').reset_index()

        total_steps = len(df_operacional)
        self.results = []
        operou_hoje = False

        batch_res = self.ia.predizer_lote(df_operacional)

        for i in range(100, total_steps - 60):
            if operou_hoje: break
            hora_atual = df_operacional.iloc[i]['time'].hour
            if hora_atual >= 12: break

            if i not in batch_res.index: continue

            p_info = batch_res.loc[i]
            prob = p_info['prob']
            voto_idx = int(p_info['voto'])
            voto_str = "COMPRA" if voto_idx == 1 else ("VENDA" if voto_idx == 2 else "NEUTRO")

            # Filtro de Convicção IA
            if prob > 65 and voto_str != "NEUTRO":
                preco_entrada = df_operacional.iloc[i]['close']
                direcao = voto_str

                # NOVO SETUP PROFISSIONAL:
                # Proteção no 0 após 150 pts (Protege o trade logo)
                # Alvo parcial ou Alvo final estendido
                gatilho_be = 150
                stop_inicial = 250
                protegido = False
                pnl_final = 0
                max_pnl = 0

                for j in range(i+1, total_steps):
                    high = df_operacional.iloc[j]['high']
                    low = df_operacional.iloc[j]['low']

                    if direcao == "COMPRA":
                        pnl_atual_pico = high - preco_entrada
                        pnl_atual_low = low - preco_entrada

                        if not protegido:
                            if pnl_atual_low <= -stop_inicial:
                                pnl_final = -stop_inicial; break
                            if pnl_atual_pico >= gatilho_be:
                                protegido = True
                        else:
                            if pnl_atual_low <= 0: # Stop no 0
                                pnl_final = 0; break

                        max_pnl = max(max_pnl, pnl_atual_pico)
                    else: # VENDA
                        pnl_atual_pico = preco_entrada - low
                        pnl_atual_high = preco_entrada - high

                        if not protegido:
                            if pnl_atual_high <= -stop_inicial:
                                pnl_final = -stop_inicial; break
                            if pnl_atual_pico >= gatilho_be:
                                protegido = True
                        else:
                            if pnl_atual_high <= 0: # Stop no 0
                                pnl_final = 0; break

                        max_pnl = max(max_pnl, pnl_atual_pico)

                if pnl_final == 0 and (max_pnl > 0 or protegido):
                    # Encerra no fim do dia se não pegou stop
                    p_fim = df_operacional.iloc[-1]['close']
                    pnl_final = (p_fim - preco_entrada) if direcao == "COMPRA" else (preco_entrada - p_fim)

                self.results.append({
                    "data": df_operacional.iloc[i]['time'].strftime('%H:%M'),
                    "tipo": direcao, "prob": f"{prob:.1f}%",
                    "pnl": round(pnl_final, 0), "max_pnl": round(max_pnl, 0)
                })
                operou_hoje = True
        return {"status": "concluido"}

def run_test():
    if not mt5.initialize(): return
    tester = BacktestDirecionalUnico()
    hoje = datetime(2026, 6, 17)
    datas = []
    # Usar datas conhecidas de volatilidade
    while len(datas) < 5:
        d = hoje - timedelta(days=random.randint(5, 60))
        if d.weekday() < 5:
            d_str = d.strftime('%Y-%m-%d')
            if d_str not in datas: datas.append(d_str)

    print("--- TESTE OPERACIONAL 2: DIRECIONAL (BE em 150 pts, SL 250) ---")
    total = 0
    for d in datas:
        tester.executar_simulacao_direcional("WIN$", d)
        if tester.results:
            t = tester.results[0]
            print(f"[{d}] {t['data']} | {t['tipo']} | Pico: {t['max_pnl']} | Final: {t['pnl']} pts")
            total += t['pnl']
        else: print(f"[{d}] Sem sinal.")
    print(f"\nResultado Acumulado: {total} pontos")
    mt5.shutdown()

if __name__ == "__main__":
    run_test()

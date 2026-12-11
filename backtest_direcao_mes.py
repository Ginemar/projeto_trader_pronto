import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from core.backtest_manager import BacktestManager
from machine_learning.modelo_ia import TradingIA
from core.orquestrador import OrquestradorGlobal

class AnalisadorDirecional(BacktestManager):
    def analisar_mes(self, ativo_nome, mes, ano):
        if not mt5.initialize(): return {"error": "MT5 não iniciado"}
        if self.ia is None: self.ia = TradingIA()
        if self.orquestrador is None: self.orquestrador = OrquestradorGlobal()

        ativo = "WIN$"
        inicio_mes = datetime(ano, mes, 1)
        if mes == 12:
            fim_mes = datetime(ano + 1, 1, 1)
        else:
            fim_mes = datetime(ano, mes + 1, 1)

        print(f"--- ANALISANDO PRECISÃO DIRECIONAL: {mes}/{ano} ({ativo}) ---")

        dias_com_sinal = 0
        acertos_direcao = 0
        erros_direcao = 0
        neutros_ou_be = 0
        pontos_totais = 0

        data_atual = inicio_mes
        while data_atual < fim_mes:
            if data_atual.weekday() < 5:
                d_str = data_atual.strftime('%Y-%m-%d')
                res = self.executar_simulacao_v2(ativo, d_str)

                if res and "error" not in res:
                    trade = res[0]
                    dias_com_sinal += 1
                    pontos_totais += trade['pnl']

                    if trade['pnl'] > 50:
                        acertos_direcao += 1
                        status = "✅ WIN"
                    elif trade['pnl'] == 0:
                        neutros_ou_be += 1
                        status = "⚪ BE"
                    else:
                        erros_direcao += 1
                        status = "❌ LOSS"

                    print(f"[{d_str}] {trade['tipo']} | Pico: {trade['max_pnl']} pts | Final: {trade['pnl']} pts | {status}")

            data_atual += timedelta(days=1)

        print("\n" + "="*50)
        print(f"RESUMO DIRECIONAL V2 - {mes}/{ano}")
        print(f"Dias com Operação: {dias_com_sinal}")
        print(f"Acertos (Picks): {acertos_direcao}")
        print(f"Losses: {erros_direcao}")
        print(f"Breakevens: {neutros_ou_be}")
        print(f"Winrate: {(acertos_direcao/dias_com_sinal*100 if dias_com_sinal > 0 else 0):.1f}%")
        print(f"Saldo Final: {pontos_totais:.0f} pts")
        print("="*50)
        mt5.shutdown()

    def executar_simulacao_v2(self, ativo, data_str):
        inicio = datetime.strptime(data_str, '%Y-%m-%d')
        fim = inicio + timedelta(days=1)
        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None or len(rates) < 300: return None

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df_op = df.set_index('time').between_time('09:15', '17:30').reset_index()

        batch_res = self.ia.predizer_lote(df_op)
        for i in range(100, len(df_op) - 60):
            if df_op.iloc[i]['time'].hour >= 12: break

            p_info = batch_res.loc[i]
            if p_info['prob'] > 62 and p_info['voto'] != 0:
                direcao = "COMPRA" if p_info['voto'] == 1 else "VENDA"
                preco_entrada = df_op.iloc[i]['close']

                # REGRAS V2:
                # 1. BE em 200 pts (Andou 200, protege no 0)
                # 2. Alvo Fixo 500 pts (Garante lucro)
                # 3. Stop 300 pts
                alvo = 500
                gatilho_be = 200
                stop_inicial = 300
                max_pnl = 0
                pnl_final = 0
                protegido = False

                for j in range(i+1, len(df_op)):
                    high = df_op.iloc[j]['high']
                    low = df_op.iloc[j]['low']

                    if direcao == "COMPRA":
                        p_pico = high - preco_entrada
                        p_fundo = low - preco_entrada
                        max_pnl = max(max_pnl, p_pico)

                        if p_pico >= alvo: pnl_final = alvo; break
                        if not protegido:
                            if p_fundo <= -stop_inicial: pnl_final = -stop_inicial; break
                            if p_pico >= gatilho_be: protegido = True
                        else:
                            if p_fundo <= 0: pnl_final = 0; break
                    else:
                        p_pico = preco_entrada - low
                        p_topo = preco_entrada - high
                        max_pnl = max(max_pnl, p_pico)

                        if p_pico >= alvo: pnl_final = alvo; break
                        if not protegido:
                            if p_topo <= -stop_inicial: pnl_final = -stop_inicial; break
                            if p_pico >= gatilho_be: protegido = True
                        else:
                            if p_topo <= 0: pnl_final = 0; break

                if pnl_final == 0 and (max_pnl > 0 or protegido):
                    c_fim = df_op.iloc[-1]['close']
                    pnl_final = (c_fim - preco_entrada) if direcao == "COMPRA" else (preco_entrada - c_fim)

                return [{
                    "tipo": direcao, "prob": f"{p_info['prob']:.1f}%",
                    "pnl": pnl_final, "max_pnl": max_pnl
                }]
        return None

if __name__ == "__main__":
    analisador = AnalisadorDirecional()
    analisador.analisar_mes("WIN$", 5, 2026)

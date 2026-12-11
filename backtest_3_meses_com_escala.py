import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from core.backtest_manager import BacktestManager
from machine_learning.modelo_ia import TradingIA
from core.orquestrador import OrquestradorGlobal

class BacktestEscalavel(BacktestManager):
    def executar(self, ativo_nome, inicio_data, fim_data):
        if not mt5.initialize(): return {"error": "MT5 não iniciado"}
        if self.ia is None: self.ia = TradingIA()
        if self.orquestrador is None: self.orquestrador = OrquestradorGlobal()

        ativo = "WIN$"
        print(f"--- BACKTEST 3 MESES: ESTRATÉGIA DIRECIONAL COM AVANÇO AUTOMÁTICO ---")
        print(f"Período: {inicio_data.strftime('%d/%m/%Y')} até {fim_data.strftime('%d/%m/%Y')}")
        print(f"Regra: 1 Trade/Dia | Alvo 500 | SL 300 | BE 200 | 1 Contrato a cada R$ 2000\n")

        banca_inicial = 2000.0
        banca_atual = banca_inicial
        capital_por_contrato = 2000.0

        resultados_diarios = []
        data_atual = inicio_data

        while data_atual <= fim_data:
            if data_atual.weekday() < 5:
                d_str = data_atual.strftime('%Y-%m-%d')

                # Cálculo do Lote Dinâmico (Avanço Automático)
                lote = max(1, int(banca_atual / capital_por_contrato))

                res = self.simular_dia(ativo, d_str)

                if res:
                    trade = res[0]
                    lucro_financeiro = trade['pnl'] * 0.20 * lote
                    banca_atual += lucro_financeiro

                    status = "WIN" if trade['pnl'] > 0 else ("BE" if trade['pnl'] == 0 else "LOSS")
                    resultados_diarios.append({
                        "data": d_str,
                        "tipo": trade['tipo'],
                        "pnl_pts": trade['pnl'],
                        "lote": lote,
                        "lucro_brl": lucro_financeiro,
                        "banca": banca_atual
                    })
                    print(f"[{d_str}] {trade['tipo']} | Lote: {lote} | PnL: {trade['pnl']} pts | R$ {lucro_financeiro:.2f} | Banca: R$ {banca_atual:.2f} | {status}")

            data_atual += timedelta(days=1)

        # Resumo Final
        total_dias = len(resultados_diarios)
        vitorias = sum(1 for d in resultados_diarios if d['pnl_pts'] > 0)
        lucro_total = banca_atual - banca_inicial
        drawdown_max = self._calcular_drawdown(resultados_diarios)

        print("\n" + "="*60)
        print(f"RESUMO FINAL DO TRIMESTRE")
        print(f"Banca Inicial: R$ {banca_inicial:.2f}")
        print(f"Banca Final:   R$ {banca_atual:.2f}")
        print(f"Lucro Total:   R$ {lucro_total:.2f} ({ (lucro_total/banca_inicial*100):.1f}%)")
        print(f"Dias Operados: {total_dias}")
        print(f"Taxa de Acerto: {(vitorias/total_dias*100 if total_dias > 0 else 0):.1f}%")
        print(f"Drawdown Máx:  R$ {drawdown_max:.2f}")
        print(f"Lote Final:    {max(1, int(banca_atual / capital_por_contrato))} contratos")
        print("="*60)
        mt5.shutdown()

    def _calcular_drawdown(self, resultados):
        max_banca = 0
        max_dd = 0
        banca = 2000
        for r in resultados:
            banca += r['lucro_brl']
            if banca > max_banca: max_banca = banca
            dd = max_banca - banca
            if dd > max_dd: max_dd = dd
        return max_dd

    def simular_dia(self, ativo, data_str):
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

                return [{"tipo": direcao, "pnl": pnl_final, "max_pnl": max_pnl}]
        return None

if __name__ == "__main__":
    backtest = BacktestEscalavel()
    # Testando os últimos 3 meses antes da data de hoje do sistema (17/06/2026)
    fim = datetime(2026, 6, 17)
    inicio = fim - timedelta(days=90)
    backtest.executar("WIN$", inicio, fim)

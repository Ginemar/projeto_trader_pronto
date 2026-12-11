import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from core.backtest_manager import BacktestManager
from machine_learning.modelo_ia import TradingIA

class AnalisadorHorarios(BacktestManager):
    def analisar_periodo(self, ativo_nome, inicio_data, fim_data):
        if not mt5.initialize(): return
        if self.ia is None: self.ia = TradingIA()

        ativo = "WIN$"
        data_atual = inicio_data
        horarios = []

        while data_atual <= fim_data:
            if data_atual.weekday() < 5:
                res = self.simular_dia(ativo, data_atual.strftime('%Y-%m-%d'))
                if res:
                    horarios.append(res[0]['hora'])
            data_atual += timedelta(days=1)

        if horarios:
            # Converter horários para minutos desde 00:00 para média
            minutos = []
            for h in horarios:
                h_obj = datetime.strptime(h, "%H:%M")
                minutos.append(h_obj.hour * 60 + h_obj.minute)

            media_minutos = sum(minutos) / len(minutos)
            hora_media = f"{int(media_minutos // 60):02d}:{int(media_minutos % 60):02d}"

            print(f"\n--- ANÁLISE DE HORÁRIOS ---")
            print(f"Total de Trades: {len(horarios)}")
            print(f"Primeiro Trade: {horarios[0]}")
            print(f"Último Trade: {horarios[-1]}")
            print(f"HORÁRIO MÉDIO DE ENTRADA: {hora_media}")
            print(f"Janela mais frequente: {min(horarios)} até {max(horarios)}")

        mt5.shutdown()

    def simular_dia(self, ativo, data_str):
        inicio = datetime.strptime(data_str, '%Y-%m-%d')
        fim = inicio + timedelta(days=1)
        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None or len(rates) < 300: return None
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df_op = df.set_index('time').between_time('09:15', '12:00').reset_index()
        if df_op.empty: return None

        batch_res = self.ia.predizer_lote(df_op)
        for i in range(100, len(df_op)):
            p_info = batch_res.loc[i]
            if p_info['prob'] > 62 and p_info['voto'] != 0:
                return [{"hora": df_op.iloc[i]['time'].strftime('%H:%M')}]
        return None

if __name__ == "__main__":
    analisador = AnalisadorHorarios()
    fim = datetime(2026, 6, 17)
    inicio = fim - timedelta(days=30)
    analisador.analisar_periodo("WIN$", inicio, fim)

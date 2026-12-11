import pandas as pd
import numpy as np
from machine_learning.modelo_ia import TradingIA
from core.status import Status

class WalkForwardValidator:
    """
    Implementa Validação Walk-Forward EXAUSTIVA com métricas de Pontos e Drawdown.
    """
    def __init__(self, n_windows=3, train_pct=0.7):
        self.n_windows = n_windows
        self.train_pct = train_pct

    def validar(self, df):
        Status.ia_diz(f"🚀 Iniciando Backtest Exaustivo (Walk-Forward) em {self.n_windows} janelas...")

        total_size = len(df)
        if total_size < 1000: return {"score": 0.5, "pontos": 0, "drawdown": 0}

        window_size = total_size // self.n_windows
        results = []

        for i in range(self.n_windows):
            start_idx = i * (window_size // 2)
            end_idx = start_idx + window_size
            if end_idx > total_size: break

            current_df = df.iloc[start_idx:end_idx].copy()
            split = int(len(current_df) * self.train_pct)
            train_data = current_df.iloc[:split]
            test_data = current_df.iloc[split:]

            temp_ia = TradingIA()
            temp_ia.treinar(train_data)

            # Executa a simulação na janela
            stats = self.avaliar_ia(temp_ia, test_data)
            results.append(stats)

            Status.ia_diz(f"--- [JANELA {i+1}] Pontos: {stats['pontos']} | DD: {stats['drawdown']} pts | Precisão: {round(stats['score']*100, 1)}% ---")

        # Consolida médias
        avg_score = np.mean([r['score'] for r in results])
        total_pontos = sum([r['pontos'] for r in results])
        max_dd = max([r['drawdown'] for r in results])

        return {
            "score": avg_score,
            "pontos": total_pontos,
            "drawdown": max_dd
        }

    def avaliar_ia(self, ia, df_teste):
        """Simula operações em LOTE (Batch) para máxima velocidade"""
        try:
            # Predição em lote de uma vez só!
            predicoes = ia.predizer_lote(df_teste)
            if predicoes.empty: return {"score": 0.5, "pontos": 0, "drawdown": 0, "trades": 0}

            # Merge com os targets reais
            eval_df = predicoes.join(df_teste[['target']], how='inner')
            eval_df = eval_df[eval_df['target'] != 0] # Filtra momentos sem movimento

            # Filtro de Confiança (Equivalente ao threshold do robô)
            eval_df = eval_df[eval_df['prob'] > 62]

            if eval_df.empty: return {"score": 0.5, "pontos": 0, "drawdown": 0, "trades": 0}

            # Cálculo de Lucro/Prejuízo Vetorizado
            # predicao == target_real ? 300 : -150
            eval_df['pnl'] = np.where(eval_df['voto'] == eval_df['target'], 300, -150)

            saldo_pontos = eval_df['pnl'].sum()
            correct = (eval_df['voto'] == eval_df['target']).sum()
            signals = len(eval_df)

            # Drawdown
            curva = eval_df['pnl'].cumsum()
            picos = curva.cummax()
            max_dd = (picos - curva).max()

            precisao = correct / signals if signals > 0 else 0.5

            return {
                "score": precisao,
                "pontos": int(saldo_pontos),
                "drawdown": int(max_dd),
                "trades": signals
            }
        except Exception as e:
            print(f"Erro na avaliação OOS: {e}")
            return {"score": 0.5, "pontos": 0, "drawdown": 0, "trades": 0}
        except Exception as e:
            print(f"Erro na avaliação OOS: {e}")
            return {"score": 0.5, "pontos": 0, "drawdown": 0, "trades": 0}

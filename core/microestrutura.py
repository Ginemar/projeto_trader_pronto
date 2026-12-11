import MetaTrader5 as mt5
import time
import pandas as pd
import numpy as np

class Microestrutura:
    def __init__(self):
        self.delta_diario = 0
        self.ultimo_tick_time = 0
        self.books_assinados = set()

    def assinar_book(self, ativo):
        """Assina o book de ofertas para o ativo se ainda não estiver assinado."""
        if ativo not in self.books_assinados:
            if mt5.market_book_add(ativo):
                self.books_assinados.add(ativo)
                return True
            return False
        return True

    def analisar_book_liquidez(self, ativo):
        if not self.assinar_book(ativo):
            return {"vies": "NEUTRO", "forca_pressao": 0}

        items = mt5.market_book_get(ativo)
        if items is None or len(items) == 0:
            return {"vies": "NEUTRO", "forca_pressao": 0}

        bids = [it for it in items if it.type in [mt5.BOOK_TYPE_BUY, mt5.BOOK_TYPE_BUY_MARKET]]
        asks = [it for it in items if it.type in [mt5.BOOK_TYPE_SELL, mt5.BOOK_TYPE_SELL_MARKET]]

        if not bids or not asks:
            return {"vies": "NEUTRO", "forca_pressao": 0}

        vol_compra = sum(it.volume for it in bids)
        vol_venda = sum(it.volume for it in asks)

        escoras_compra = [it for it in bids if it.volume > vol_compra * 0.15]
        escoras_venda = [it for it in asks if it.volume > vol_venda * 0.15]

        vies = "NEUTRO"
        forca = 1.0

        if vol_compra > vol_venda * 1.3:
            vies = "COMPRA"
            forca = vol_compra / (vol_venda + 1)
        elif vol_venda > vol_compra * 1.3:
            vies = "VENDA"
            forca = vol_venda / (vol_compra + 1)

        return {
            "vies": vies,
            "forca_pressao": round(float(forca), 2),
            "n_escoras_compra": len(escoras_compra),
            "n_escoras_venda": len(escoras_venda),
            "total_vol_compra": float(vol_compra),
            "total_vol_venda": float(vol_venda)
        }

    def detectar_agressao_sequencial(self, ativo):
        ticks = mt5.copy_ticks_from(ativo, int(time.time()) - 60, 100, mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) == 0: return "NEUTRO"
        sequencia_compra = 0
        sequencia_venda = 0
        volume_minimo = 5
        for t in ticks[-10:]:
            if t['last'] >= t['ask'] and t['volume'] >= volume_minimo:
                sequencia_compra += 1
                sequencia_venda = 0
            elif t['last'] <= t['bid'] and t['volume'] >= volume_minimo:
                sequencia_venda += 1
                sequencia_compra = 0
            if sequencia_compra >= 3: return "AGRESSAO_COMPRA_SEQUENCIAL"
            if sequencia_venda >= 3: return "AGRESSAO_VENDA_SEQUENCIAL"
        return "NORMAL"

    def analisar_imbalance_niveis(self, ativo, n_ticks=200):
        ticks = mt5.copy_ticks_range(ativo, int(time.time()) - 60, int(time.time()), mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) < 10: return {"imbalance": "NEUTRO", "niveis": []}
        df = pd.DataFrame(ticks)
        df['agressao'] = np.where(df['last'] >= df['ask'], 'BUY', np.where(df['last'] <= df['bid'], 'SELL', 'NEUTRAL'))
        summary = df.groupby(['last', 'agressao'])['volume'].sum().unstack().fillna(0)
        if 'BUY' not in summary: summary['BUY'] = 0
        if 'SELL' not in summary: summary['SELL'] = 0
        summary['ratio'] = summary['BUY'] / (summary['SELL'] + 0.1)
        high_imbalance_buy = summary[summary['ratio'] > 3.0]
        high_imbalance_sell = summary[summary['ratio'] < 0.33]
        res = "NEUTRO"
        if len(high_imbalance_buy) > len(high_imbalance_sell): res = "IMBALANCE_COMPRA"
        elif len(high_imbalance_sell) > len(high_imbalance_buy): res = "IMBALANCE_VENDA"
        return {"imbalance": res, "total_niveis": len(summary)}

    def medir_velocidade_tape(self, ativo, n_ticks=50):
        ticks = mt5.copy_ticks_from(ativo, int(time.time()) - 10, n_ticks, mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) < 2: return 0.0
        tempo_total = ticks[-1]['time'] - ticks[0]['time']
        if tempo_total <= 0: return float(len(ticks))
        return round(float(len(ticks) / tempo_total), 2)

    def fluxo_agressao(self, ativo):
        last_tick = mt5.symbol_info_tick(ativo)
        if not last_tick:
             return { "status": "NEUTRO", "buy_vol": 0.0, "sell_vol": 0.0, "buy_pct": 50.0,
                      "sell_pct": 50.0, "delta": 0.0, "divergencia": "False", "absorcao": "False", "forca_fluxo": 0.0 }

        ticks = mt5.copy_ticks_from(ativo, last_tick.time - 60, 1000, mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) == 0:
            return { "status": "NEUTRO", "buy_vol": 0.0, "sell_vol": 0.0, "buy_pct": 50.0,
                      "sell_pct": 50.0, "delta": 0.0, "divergencia": "False", "absorcao": "False", "forca_fluxo": 0.0 }

        buy_volume = 0.0
        sell_volume = 0.0
        delta_acumulado = 0.0

        for t in ticks:
            flags = t['flags']
            vol_tick = float(t['volume'])
            is_buy = (flags & mt5.TICK_FLAG_BUY) or (flags & 32) or (t['last'] >= t['ask'] and t['ask'] > 0)
            is_sell = (flags & mt5.TICK_FLAG_SELL) or (flags & 64) or (t['last'] <= t['bid'] and t['bid'] > 0)

            if is_buy:
                buy_volume += vol_tick
                delta_acumulado += vol_tick
            elif is_sell:
                sell_volume += vol_tick
                delta_acumulado -= vol_tick
            else:
                buy_volume += vol_tick / 2
                sell_volume += vol_tick / 2

        preco_atual = float(ticks[-1]['last'])
        preco_inicial = float(ticks[0]['last'])
        variacao_preco = preco_atual - preco_inicial

        absorcao = "False"
        vol_total = buy_volume + sell_volume
        if vol_total > 0:
            forca_delta = abs(delta_acumulado) / vol_total
            if forca_delta > 0.25:
                if delta_acumulado > 0 and variacao_preco <= 0:
                    absorcao = "ABSORCAO_VENDA"
                elif delta_acumulado < 0 and variacao_preco >= 0:
                    absorcao = "ABSORCAO_COMPRA"

        divergencia = "False"
        if variacao_preco > 0 and delta_acumulado < 0:
            divergencia = "DIVERGENCIA_BULLISH"
        elif variacao_preco < 0 and delta_acumulado > 0:
            divergencia = "DIVERGENCIA_BEARISH"

        status = "NEUTRO"
        if buy_volume > sell_volume * 1.5: status = "COMPRA_FORTE"
        elif sell_volume > buy_volume * 1.5: status = "VENDA_FORTE"

        percentual_comprador = (buy_volume / vol_total * 100) if vol_total > 0 else 50.0
        percentual_vendedor = (sell_volume / vol_total * 100) if vol_total > 0 else 50.0

        return {
            "status": str(status),
            "buy_vol": float(buy_volume),
            "sell_vol": float(sell_volume),
            "buy_pct": float(round(percentual_comprador, 1)),
            "sell_pct": float(round(percentual_vendedor, 1)),
            "delta": float(delta_acumulado),
            "divergencia": str(divergencia),
            "absorcao": str(absorcao),
            "forca_fluxo": float(round(abs(delta_acumulado) / (vol_total + 1) * 100, 1))
        }

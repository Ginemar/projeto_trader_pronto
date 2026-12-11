import MetaTrader5 as mt5
import json
import os
import sys

class TrailingStop:
    def __init__(self):
        self.magic_number = 123456

    def _carregar_parametros(self, ativo):
        """Lê os parâmetros diretamente do arquivo de configuração para evitar erros de estado."""
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        caminho = os.path.join(base_path, "configuracoes.json")
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                config = json.load(f)
                self.magic_number = config.get("magic_number", 123456)

                prefixo = "WIN" if "WIN" in ativo.upper() else "FOREX"
                params = config.get("parametros_ativos", {}).get(prefixo, {})

                return {
                    "inicio": params.get("trail_inicio", 400),
                    "dist": params.get("trail_dist", 300)
                }
        except:
            return {"inicio": 400, "dist": 300}

    def aplicar(self, ativo):
        params = self._carregar_parametros(ativo)
        dist_pts = params["dist"]
        inicio_pts = params["inicio"]

        posicoes = mt5.positions_get(symbol=ativo)
        if posicoes is None or len(posicoes) == 0:
            return

        for posicao in posicoes:
            # Filtra estritamente por este robô
            if posicao.magic != self.magic_number:
                continue

            ticket = posicao.ticket
            tipo = posicao.type
            preco_abertura = posicao.price_open
            sl_atual = posicao.sl
            tp_atual = posicao.tp

            tick = mt5.symbol_info_tick(ativo)
            if tick is None: continue

            symbol_info = mt5.symbol_info(ativo)
            tick_size = symbol_info.trade_tick_size if symbol_info else 1.0

            # --- LÓGICA DE COMPRA ---
            if tipo == mt5.POSITION_TYPE_BUY:
                preco_atual = tick.bid
                pnl_pontos = (preco_atual - preco_abertura) / tick_size

                # O novo SL deve estar a 'dist' pontos do preço atual
                novo_sl = round((preco_atual - (dist_pts * tick_size)) / tick_size) * tick_size

                if pnl_pontos >= inicio_pts:
                    # Só move se o novo SL for maior que o atual (proteção crescente)
                    if sl_atual == 0 or novo_sl > sl_atual + (tick_size * 2):
                        request = {
                            "action": mt5.TRADE_ACTION_SLTP,
                            "symbol": ativo,
                            "position": ticket,
                            "sl": float(novo_sl),
                            "tp": float(tp_atual)
                        }
                        res = mt5.order_send(request)
                        if res.retcode == mt5.TRADE_RETCODE_DONE:
                            print(f"✅ [TRAILING] {ativo}: SL movido para {novo_sl} (+{pnl_pontos:.0f} pts)")

            # --- LÓGICA DE VENDA ---
            elif tipo == mt5.POSITION_TYPE_SELL:
                preco_atual = tick.ask
                pnl_pontos = (preco_abertura - preco_atual) / tick_size

                novo_sl = round((preco_atual + (dist_pts * tick_size)) / tick_size) * tick_size

                if pnl_pontos >= inicio_pts:
                    # Só move se o novo SL for menor que o atual (venda)
                    if sl_atual == 0 or novo_sl < sl_atual - (tick_size * 2):
                        request = {
                            "action": mt5.TRADE_ACTION_SLTP,
                            "symbol": ativo,
                            "position": ticket,
                            "sl": float(novo_sl),
                            "tp": float(tp_atual)
                        }
                        res = mt5.order_send(request)
                        if res.retcode == mt5.TRADE_RETCODE_DONE:
                            print(f"✅ [TRAILING] {ativo}: SL movido para {novo_sl} (+{pnl_pontos:.0f} pts)")

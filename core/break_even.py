import MetaTrader5 as mt5

class BreakEven:

    def __init__(self):
        # Gatilho de Break Even (Ajustado para proteger mais rápido)
        self.gatilho = 50 # Pontos de lucro para ativar
        self.offset = 10  # Pontos acima do preço de entrada (Garante o custo da corretagem)

    # ==========================================
    # APLICAR BREAK EVEN
    # ==========================================

    def aplicar(self, ativo):
        from core.estado import estado

        # Pega os valores decididos pela IA ou usa o padrão
        gatilho_atual = estado.get("be_gatilho", 60)
        offset_atual = estado.get("be_offset", 10)
        magic_atual = estado.get("magic_number", 123456)

        posicoes = mt5.positions_get(
            symbol=ativo
        )

        if posicoes is None:
            return

        if len(posicoes) == 0:
            return

        for posicao in posicoes:
            # Filtra apenas ordens deste robô
            if posicao.magic != magic_atual:
                continue

            ticket = posicao.ticket

            tipo = posicao.type

            preco_abertura = posicao.price_open

            sl_atual = posicao.sl

            tp_atual = posicao.tp

            tick = mt5.symbol_info_tick(

                ativo

            )

            if tick is None:

                continue

            # ==================================
            # COMPRA
            # ==================================

            symbol_info = mt5.symbol_info(ativo)
            tick_size = symbol_info.trade_tick_size if symbol_info else 1.0

            if tipo == mt5.POSITION_TYPE_BUY:
                preco_atual = tick.bid
                # Calcula lucro em pontos reais (ticks)
                pnl_pontos = (preco_atual - preco_abertura) / tick_size
                # Novo SL no preço de abertura + offset em pontos
                novo_sl = round((preco_abertura + (offset_atual * tick_size)) / tick_size) * tick_size

                if pnl_pontos >= gatilho_atual:
                    if sl_atual < novo_sl:
                        request = {
                            "action": mt5.TRADE_ACTION_SLTP,
                            "symbol": ativo,
                            "position": ticket,
                            "sl": float(novo_sl),
                            "tp": float(tp_atual)
                        }
                        mt5.order_send(request)
                        print(f"[IA-BE] Compra protegida em +{pnl_pontos:.0f} pts")

            # ==================================
            # VENDA
            # ==================================
            elif tipo == mt5.POSITION_TYPE_SELL:
                preco_atual = tick.ask
                pnl_pontos = (preco_abertura - preco_atual) / tick_size
                novo_sl = round((preco_abertura - (offset_atual * tick_size)) / tick_size) * tick_size

                if pnl_pontos >= gatilho_atual:
                    if sl_atual == 0 or sl_atual > novo_sl:
                        request = {
                            "action": mt5.TRADE_ACTION_SLTP,
                            "symbol": ativo,
                            "position": ticket,
                            "sl": float(novo_sl),
                            "tp": float(tp_atual)
                        }
                        mt5.order_send(request)
                        print(f"[IA-BE] Venda protegida em +{pnl_pontos:.0f} pts")

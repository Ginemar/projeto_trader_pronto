import MetaTrader5 as mt5
import json
import os
import sys
from core.self_diagnosis import SelfDiagnosis
from core.circuit_breaker import CircuitBreaker

class ExecutorOrdens:
    def __init__(self):
        self.max_spread = {"WIN": 20, "WDO": 1.5} # Spread máximo aceitável
        self.diagnosis = SelfDiagnosis()
        self.breaker = CircuitBreaker()
        # Inicializa magic_number
        self.magic_number = self._carregar_magic_number()
        print(f"Executor de ordens iniciado com Magic Number: {self.magic_number}")

    def _carregar_magic_number(self):
        """Carrega o magic number do arquivo de configuração em tempo real."""
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        caminho_config = os.path.join(base_dir, "configuracoes.json")
        try:
            if os.path.exists(caminho_config):
                with open(caminho_config, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    return int(cfg.get("magic_number", 123456))
        except Exception as e:
            print(f"Erro ao carregar magic number: {e}")
        return 123456

    def _sincronizar(self):
        """Garante que o magic number esteja atualizado antes de qualquer operação."""
        self.magic_number = self._carregar_magic_number()

    def _validar_spread(self, ativo):
        symbol_info = mt5.symbol_info(ativo)
        if not symbol_info: return False

        spread = symbol_info.spread

        # Busca limite no config
        prefixo = "WIN" if "WIN" in ativo else ("WDO" if "WDO" in ativo else ("BIT" if "BIT" in ativo else "WIN"))

        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        caminho_config = os.path.join(base_dir, "configuracoes.json")

        try:
            if os.path.exists(caminho_config):
                with open(caminho_config, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    limite = cfg.get("parametros_ativos", {}).get(prefixo, {}).get("max_spread", 100)
            else:
                limite = self.max_spread.get(prefixo, 100)
        except Exception as e:
            print(f"Erro ao ler config (Spread): {e}")
            limite = self.max_spread.get(prefixo, 100)

        if spread > limite:
            from core.status import Status
            Status.ia_diz(f"⚠️ [{ativo}] Spread muito alto: {spread} (Limite: {limite})")
            return False
        return True

    def comprar(self, ativo, lote, stop, gain):
        self._sincronizar()
        if not self._validar_spread(ativo): return None
        tick = mt5.symbol_info_tick(ativo)
        if tick is None: return None

        symbol_info = mt5.symbol_info(ativo)
        if not symbol_info: return None

        # Normalização dos Stops e Ganhos (Ajustado para evitar Erro 10016)
        tick_size = symbol_info.trade_tick_size
        preco = tick.ask

        # Garante que o Stop e o Gain respeitem o tick_size (ex: múltiplos de 5 no WIN)
        sl_points = round(stop / tick_size) * tick_size
        tp_points = round(gain / tick_size) * tick_size

        if symbol_info.digits >= 4: # Forex
            sl = preco - sl_points
            tp = preco + tp_points
        else:
            sl = round((preco - sl_points) / tick_size) * tick_size
            tp = round((preco + tp_points) / tick_size) * tick_size

        # Verificação Final de Segurança: O Stop não pode ser igual ao preço de entrada
        if sl == preco: sl = preco - (tick_size * 20) # Força 100 pontos de folga se der erro
        if tp == preco: tp = preco + (tick_size * 20)

        # Garante precisão decimal conforme o ativo
        sl = round(float(sl), symbol_info.digits)
        tp = round(float(tp), symbol_info.digits)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": ativo,
            "volume": float(lote),
            "type": mt5.ORDER_TYPE_BUY,
            "price": preco,
            "sl": float(sl),
            "tp": float(tp),
            "deviation": 20,
            "magic": int(self.magic_number),
            "comment": "TRADER_IA",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        self.diagnosis.analisar_execucao(request, result)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            erro_msg = result.comment if result else "Sem resposta do MT5"
            self.breaker.registrar_falha(f"Compra {ativo}: {erro_msg}")
            return None

        self.breaker.registrar_sucesso()
        return result.order

    def vender(self, ativo, lote, stop, gain):
        self._sincronizar()
        if not self._validar_spread(ativo): return None
        tick = mt5.symbol_info_tick(ativo)
        if tick is None: return None

        symbol_info = mt5.symbol_info(ativo)
        if not symbol_info: return None

        # Normalização dos Stops e Ganhos (Ajustado para evitar Erro 10016)
        tick_size = symbol_info.trade_tick_size
        preco = tick.bid

        # Garante que o Stop e o Gain respeitem o tick_size
        sl_points = round(stop / tick_size) * tick_size
        tp_points = round(gain / tick_size) * tick_size

        if symbol_info.digits >= 4: # Forex
            sl = preco + sl_points
            tp = preco - tp_points
        else:
            sl = round((preco + sl_points) / tick_size) * tick_size
            tp = round((preco - tp_points) / tick_size) * tick_size

        # Verificação Final de Segurança
        if sl == preco: sl = preco + (tick_size * 20)
        if tp == preco: tp = preco - (tick_size * 20)

        # Garante precisão decimal
        sl = round(float(sl), symbol_info.digits)
        tp = round(float(tp), symbol_info.digits)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": ativo,
            "volume": float(lote),
            "type": mt5.ORDER_TYPE_SELL,
            "price": preco,
            "sl": float(sl),
            "tp": float(tp),
            "deviation": 20,
            "magic": int(self.magic_number),
            "comment": "TRADER_IA",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        self.diagnosis.analisar_execucao(request, result)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            erro_msg = result.comment if result else "Sem resposta do MT5"
            self.breaker.registrar_falha(f"Venda {ativo}: {erro_msg}")
            return None

        self.breaker.registrar_sucesso()
        return result.order

    def fechar_posicao(self, ativo, ticket, tipo, volume, motivo="SAIDA_ANTECIPADA"):
        self._sincronizar()
        """Encerra uma posição aberta no mercado"""
        print(f"Encerrando posição {ticket} em {ativo} por {motivo}...")

        tipo_ordem = mt5.ORDER_TYPE_SELL if tipo == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        preco_tick = mt5.symbol_info_tick(ativo)
        if not preco_tick: return False

        preco = preco_tick.bid if tipo_ordem == mt5.ORDER_TYPE_SELL else preco_tick.ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": ticket,
            "symbol": ativo,
            "volume": float(volume),
            "type": tipo_ordem,
            "price": float(preco),
            "deviation": 20,
            "magic": int(self.magic_number),
            "comment": f"FECHAMENTO_{motivo}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            print(f"✅ Posição {ticket} encerrada com sucesso.")
            return True
        else:
            print(f"❌ Falha ao encerrar posição {ticket}: {result.comment}")
            return False

from datetime import datetime
import threading
import os
from core.estado import estado
from core.estado_manager import EstadoManager

_lock = threading.Lock()

class Status:

    @staticmethod
    def ia_diz(mensagem):
        """Log para o Dashboard e Terminal"""
        horario = datetime.now().strftime("%H:%M:%S")
        print(f"--- [IA] {mensagem} ---") # Print imediato fora do lock

        try:
            with _lock:
                if "mensagens_ia" not in estado:
                    estado["mensagens_ia"] = []

                msg_formatada = f"[{horario}] {mensagem}"

                # Evita duplicados seguidos
                if not estado["mensagens_ia"] or estado["mensagens_ia"][-1] != msg_formatada:
                    estado["mensagens_ia"].append(msg_formatada)
                    if len(estado["mensagens_ia"]) > 20:
                        estado["mensagens_ia"].pop(0)

                    EstadoManager.salvar(estado)
        except Exception as e:
            print(f"DEBUG: Erro ao salvar estado: {e}")

    @staticmethod
    def mostrar(mensagem):
        """Status de operação no topo do Dashboard"""
        horario = datetime.now().strftime("%H:%M:%S")
        print(f"[{horario}] STATUS: {mensagem}")

        try:
            with _lock:
                estado["status"] = mensagem
                estado["ultima_atualizacao"] = horario
                EstadoManager.salvar(estado)
        except Exception as e:
            print(f"DEBUG: Erro ao atualizar status: {e}")

import os
import sys
import time
from datetime import datetime, timedelta
from machine_learning.treinar_ia import coletar_dados_e_treinar
from core.status import Status

def obter_raiz_projeto():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class SelfEvolution:
    def __init__(self, dias_para_retreinar=7):
        self.dias_para_retreinar = dias_para_retreinar
        raiz = obter_raiz_projeto()
        ml_folder = os.path.join(raiz, "machine_learning")
        if not os.path.exists(ml_folder):
            os.makedirs(ml_folder)
        self.arquivo_controle = os.path.join(ml_folder, "ultimo_treino.txt")

    def precisa_treinar(self):
        if not os.path.exists(self.arquivo_controle):
            return True
        try:
            with open(self.arquivo_controle, "r") as f:
                ultima_data = datetime.strptime(f.read().strip(), "%Y-%m-%d")
            return datetime.now() > ultima_data + timedelta(days=self.dias_para_retreinar)
        except: return True

    def executar_evolucao(self):
        if self.precisa_treinar():
            Status.mostrar("INICIANDO AUTO-EVOLUÇÃO DA IA (BIG DATA MODE)...")
            try:
                # 1. Evolução do Cérebro (Predição)
                # 200.000 candles = ~14 meses de dados M1. Ultra robustez.
                coletar_dados_e_treinar("WIN$", n_candles=200000)

                # 2. Evolução do Sentinela (Filtro de Risco)
                try:
                    from machine_learning.treinar_sentinela import treinar_ia_sentinela
                    treinar_ia_sentinela()
                except Exception as e_sent:
                    Status.mostrar(f"Aviso: Sentinela não evoluiu: {e_sent}")

                with open(self.arquivo_controle, "w") as f:
                    f.write(datetime.now().strftime("%Y-%m-%d"))
                Status.mostrar("IA E SENTINELA EVOLUÍDOS COM SUCESSO!")
                return True
            except Exception as e:
                Status.mostrar(f"ERRO NA EVOLUÇÃO: {e}")
        return False

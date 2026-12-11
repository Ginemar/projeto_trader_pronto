import json
import os
import sys
from meta_ia.gerador_estrategias import GeradorEstrategias
from meta_ia.backtest_engine import BacktestEngine
from trading_core.avaliador_global import AvaliadorGlobal

class EvolucaoEstrategias:
    """
    SISTEMA DE AUTO DESCOBERTA DE ESTRATÉGIAS
    Gera, testa e mantém apenas as estratégias que sobrevivem ao backtest.
    """
    def __init__(self, save_path="meta_ia/best_strategies.json"):
        self.gerador = GeradorEstrategias()
        self.backtest = BacktestEngine()
        self.avaliador = AvaliadorGlobal()
        self.save_path = self._obter_caminho_absoluto(save_path)
        self.melhores_estrategias = self._carregar_melhores()

    def _obter_caminho_absoluto(self, caminho_relativo):
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            # Sobe um nível para sair de meta_ia e chegar na raiz
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Garante que a pasta destino existe (ex: meta_ia)
        partes = caminho_relativo.split('/')
        if len(partes) > 1:
            pasta_destino = os.path.join(base_path, partes[0])
            if not os.path.exists(pasta_destino):
                os.makedirs(pasta_destino)
            
        return os.path.join(base_path, caminho_relativo)

    def _carregar_melhores(self):
        if os.path.exists(self.save_path):
            try:
                with open(self.save_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except: return []
        return []

    def executar_ciclo_evolutivo(self, dados_historicos):
        """Executa a descoberta de novas estratégias"""
        print(f"Iniciando Ciclo Evolutivo de Estratégias...")
        novas_candidatas = self.gerador.gerar(quantidade=50)
        resultados_ciclo = []

        for strat in novas_candidatas:
            retornos = self.backtest.executar(strat, dados_historicos)

            if len(retornos) > 10:
                score = self.avaliador.avaliar_estrategia(retornos)

                if score >= 0.75: # Critério rigoroso para entrar no hall da fama
                    resultados_ciclo.append({
                        "config": strat,
                        "performance": {
                            "score": score,
                            "trades": len(retornos),
                            "winrate": len([r for r in retornos if r > 0]) / len(retornos)
                        }
                    })

        # Adiciona as novas às melhores e mantém apenas o Top 5
        self.melhores_estrategias.extend(resultados_ciclo)
        self.melhores_estrategias = sorted(
            self.melhores_estrategias,
            key=lambda x: x['performance']['score'],
            reverse=True
        )[:5]

        self._salvar_melhores()
        print(f"Ciclo concluído. {len(resultados_ciclo)} novas estratégias descobertas.")
        return self.melhores_estrategias

    def _salvar_melhores(self):
        with open(self.save_path, 'w', encoding='utf-8') as f:
            json.dump(self.melhores_estrategias, f, indent=4)

    def obter_melhor_setup(self):
        """Retorna a estratégia #1 para o Cerebro usar como filtro extra"""
        if self.melhores_estrategias:
            return self.melhores_estrategias[0]
        return None

import random

class GeradorEstrategias:
    """
    GERADOR DE ESTRATÉGIAS (IA CRIATIVA)
    Cria combinações aleatórias de indicadores e SMC para descoberta automática.
    """
    def __init__(self):
        self.indicadores = ["RSI", "VWAP", "EMA", "FVG", "OB", "LIQUIDEZ", "AMD"]
        self.logicas = ["CONFLUENCIA", "REVERSAO", "CONTINUACAO"]

    def gerar(self, quantidade=20):
        populacao = []
        for _ in range(quantidade):
            # Seleciona de 2 a 4 indicadores aleatórios para a estratégia
            componentes = random.sample(self.indicadores, random.randint(2, 4))

            estrategia = {
                "nome": f"STRAT_{random.randint(1000, 9999)}",
                "componentes": componentes,
                "logica": random.choice(self.logicas),
                "params": {
                    "rsi_periodo": random.choice([7, 9, 14, 21]),
                    "rsi_limite_alto": random.randint(65, 80),
                    "rsi_limite_baixo": random.randint(20, 35),
                    "ema_curta": random.choice([9, 12, 20]),
                    "ema_longa": random.choice([50, 100, 200]),
                    "min_confluencias": random.randint(2, len(componentes)),
                    "offset_vwap": random.uniform(10, 50)
                },
                "score_minimo_exigido": random.uniform(0.65, 0.85)
            }
            populacao.append(estrategia)
        return populacao

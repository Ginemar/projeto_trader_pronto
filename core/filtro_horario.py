from datetime import datetime

class FiltroHorario:
    def __init__(self):
        # Apenas limites rígidos da bolsa para evitar erros de execução no leilão
        self.proibido_antes = 9 * 60 + 5  # 09:15 (espera o leilão do WIN)
        self.proibido_depois = 17 * 60 + 45 # 17:45 (final do pregão)

    def permitido(self, horario_custom=None):
        """
        Verifica se o horário é fisicamente operável na bolsa.
        A inteligência de QUAL horário é melhor fica para o KnowledgeBase.
        """
        if horario_custom:
            agora = horario_custom
        else:
            agora = datetime.now()

        # Final de semana não opera
        if agora.weekday() >= 5:
            return {"permitido": False, "motivo": "FIM_DE_SEMANA"}

        minutos_totais = agora.hour * 60 + agora.minute

        if self.proibido_antes <= minutos_totais <= self.proibido_depois:
            return {
                "permitido": True,
                "motivo": "JANELA_ABERTA"
            }

        return {
            "permitido": False,
            "motivo": f"FORA_PREGAO ({agora.strftime('%H:%M')})"
        }

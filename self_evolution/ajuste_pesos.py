class AjustePesos:

    def ajustar(self, stats, orquestrador):

        winrate = stats['winrate']

        lucro = stats['lucro']

        # =========================
        # REGRAS DE EVOLUÇÃO
        # =========================

        if winrate < 0.45:

            orquestrador.peso_ia -= 0.05

            orquestrador.peso_liquidez += 0.05

        if winrate > 0.60:

            orquestrador.peso_ia += 0.03

        if lucro < 0:

            orquestrador.peso_regime += 0.05

        # =========================

        self.clamp(orquestrador)

        return orquestrador

    def clamp(self, o):

        o.peso_ia = max(0.1, min(o.peso_ia, 0.6))

        o.peso_liquidez = max(0.1, min(o.peso_liquidez, 0.6))

        o.peso_regime = max(0.05, min(o.peso_regime, 0.4))

        o.peso_micro = max(0.05, min(o.peso_micro, 0.3))
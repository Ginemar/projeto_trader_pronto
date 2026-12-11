class RiscoAvancado:

    def __init__(self):

        # ==========================
        # CONFIGURAÇÕES
        # ==========================

        self.risco_percentual = 1.0

        self.loss_diario = -500

        self.loss_sequencia = 3

        self.operacoes_maximas = 1000

        self.reducao_apos_loss = 0.5

        # ==========================
        # CONTROLE
        # ==========================

        self.resultado_dia = 0

        self.sequencia_loss = 0

        self.operacoes_hoje = 0

    # ====================================
    # CALCULAR LOTE
    # ====================================

    def calcular_lote(

        self,
        saldo,
        stop_points

    ):

        risco = saldo * (
            self.risco_percentual / 1000
        )

        lote = risco / stop_points

        # redução após sequência negativa

        if self.sequencia_loss >= 2:

            lote *= self.reducao_apos_loss

        return round(max(lote, 1), 2)

    # ====================================
    # ATUALIZAR RESULTADO
    # ====================================

    def atualizar_resultado(self, resultado):

        self.resultado_dia += resultado

        self.operacoes_hoje += 1

        if resultado < 0:

            self.sequencia_loss += 1

        else:

            self.sequencia_loss = 0

    # ====================================
    # VERIFICAR SE PODE OPERAR
    # ====================================

    def pode_operar(self):

        # trava loss diário

        if self.resultado_dia <= self.loss_diario:

            print("TRAVA LOSS DIÁRIO")

            return False

        # trava sequência negativa

        if self.sequencia_loss >= self.loss_sequencia:

            print("TRAVA SEQUÊNCIA NEGATIVA")

            return False

        # trava quantidade operações

        if self.operacoes_hoje >= self.operacoes_maximas:

            print("LIMITE OPERAÇÕES")

            return False

        return True
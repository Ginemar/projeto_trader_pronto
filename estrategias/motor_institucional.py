class MotorInstitucional:

    def __init__(self):

        self.score_minimo = 80

    def calcular_score(

        self,
        bos,
        choch,
        sweep,
        fvg,
        tendencia

    ):

        score = 0

        motivos = []

        # =====================
        # BOS
        # =====================

        if bos == "BOS_ALTA":

            score += 20
            motivos.append("BOS_ALTA")

        elif bos == "BOS_BAIXA":

            score += 20
            motivos.append("BOS_BAIXA")

        # =====================
        # CHOCH
        # =====================

        if choch == "CHOCH_ALTA":

            score += 20
            motivos.append("CHOCH_ALTA")

        elif choch == "CHOCH_BAIXA":

            score += 20
            motivos.append("CHOCH_BAIXA")

        # =====================
        # SWEEP
        # =====================

        if sweep == "SWEEP_BOTTOM":

            score += 25
            motivos.append("SWEEP_BOTTOM")

        elif sweep == "SWEEP_TOP":

            score += 25
            motivos.append("SWEEP_TOP")

        # =====================
        # FVG
        # =====================

        if fvg is not None:

            score += 15
            motivos.append("FVG")

        # =====================
        # TENDÊNCIA
        # =====================

        if tendencia == "ALTA":

            score += 20
            motivos.append("TENDENCIA_ALTA")

        elif tendencia == "BAIXA":

            score += 20
            motivos.append("TENDENCIA_BAIXA")

        return {

            "score": score,
            "motivos": motivos,
            "executar": score >= self.score_minimo

        }
from typing import Dict, Any, Optional

class DecisionService:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.weights = config.get('pesos_confluencia', {'ia': 0.50, 'contexto': 0.20, 'liquidez': 0.15, 'regime': 0.15})

    def evaluate_entry(self, ia_result: Dict[str, Any], regime_result: Dict[str, Any], liquidity_result: Dict[str, Any], catalyst_bonus: float = 0.0) -> Dict[str, Any]:
        base_prob = ia_result.get('prob', 50) + catalyst_bonus
        ia_score = base_prob / 100.0
        if ia_result.get('prob_ruido', 0) > 45: return {'execute': False, 'reason': 'High Noise Detected by IA'}
        regime_name = regime_result.get('regime', 'LATERAL')
        regime_dir = regime_result.get('direcao', 'NEUTRO')
        ia_voto = ia_result.get('voto_final', 'NEUTRO')
        final_dir = 'NEUTRO'
        if 'TENDENCIA_ALTA' in regime_name and ia_voto == 'COMPRA': final_dir = 'COMPRA'
        elif 'TENDENCIA_BAIXA' in regime_name and ia_voto == 'VENDA': final_dir = 'VENDA'
        elif regime_name == 'EXPLOSAO': final_dir = regime_dir
        if final_dir == 'NEUTRO': return {'execute': False, 'reason': 'No Trend/IA Confluence'}
        score_reg = 1.0 if regime_result.get('operar') else 0.0
        score_liq = 1.0 if liquidity_result.get('stop_hunt') else 0.5
        w = self.weights
        final_score = (ia_score * w['ia']) + (score_reg * w['regime']) + (score_liq * w['liquidez'])
        threshold = self.config.get('threshold_final', 0.65)
        return {'execute': final_score >= threshold, 'direction': final_dir, 'score': round(final_score, 3), 'threshold': threshold, 'reason': 'Threshold Reached' if final_score >= threshold else 'Below Threshold'}

    def evaluate_learned_prediction(self, prediction: Dict[str, Any]) -> Dict[str, Any]:
        """Decide apenas pela probabilidade aprendida, sem confluência obrigatória.

        Esta regra é única para todos os ambientes; não consulta tipo de conta,
        broker ou execution_mode.
        """
        if not prediction.get("ready", False):
            return {
                "execute": False,
                "direction": "NEUTRO",
                "reason": prediction.get("reason", "Modelo ainda em aprendizagem."),
                "probability_up": prediction.get("prob_up", 0.5),
                "probability_down": prediction.get("prob_down", 0.5),
                "samples": prediction.get("samples", 0),
            }

        direction = prediction.get("direction", "NEUTRO")
        execute = bool(prediction.get("execute", False) and direction in ("COMPRA", "VENDA"))
        return {
            "execute": execute,
            "direction": direction,
            "reason": prediction.get("reason", "Sem vantagem estatística."),
            "probability_up": round(float(prediction.get("prob_up", 0.5)), 6),
            "probability_down": round(float(prediction.get("prob_down", 0.5)), 6),
            "samples": int(prediction.get("samples", 0)),
            "model_version": prediction.get("model_version"),
            "metrics": prediction.get("metrics", {}),
        }

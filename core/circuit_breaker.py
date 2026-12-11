import time
from core.status import Status

class CircuitBreaker:
    """
    Padrao Circuit Breaker para evitar execucao em ambientes instaveis.
    Monitora falhas criticas e bloqueia operacoes se ultrapassar o limite.
    """
    def __init__(self, failure_threshold=3, recovery_timeout=300):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout # 5 minutos para "esfriar"
        self.last_failure_time = 0
        self.state = "CLOSED" # CLOSED, OPEN, HALF_OPEN

    def registrar_falha(self, erro="Erro desconhecido"):
        self.failure_count += 1
        self.last_failure_time = time.time()
        Status.ia_diz(f"⚠️ Falha Crítica Registrada ({self.failure_count}/{self.failure_threshold}): {erro}")

        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            Status.ia_diz("🚨 CIRCUIT BREAKER ATIVADO! Operações bloqueadas por segurança.")

    def registrar_sucesso(self):
        if self.state == "HALF_OPEN":
            Status.ia_diz("✅ Estabilidade recuperada. Circuit Breaker fechado.")
            self.state = "CLOSED"
        self.failure_count = 0

    def esta_bloqueado(self):
        if self.state == "OPEN":
            # Verifica se já passou o tempo de recuperação
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "HALF_OPEN"
                Status.ia_diz("🔄 Circuit Breaker em modo de teste (HALF_OPEN). Tentando uma operação...")
                return False
            return True
        return False

    def kill_switch_manual(self):
        """Bloqueio total imediato"""
        self.state = "OPEN"
        self.failure_count = self.failure_threshold
        self.last_failure_time = time.time() + 86400 # Bloqueia por 24h
        Status.ia_diz("🛑 KILL SWITCH MANUAL ACIONADO! Sistema parado.")

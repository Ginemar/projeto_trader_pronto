import MetaTrader5 as mt5
from datetime import datetime, timedelta

class ContratoManager:
    """
    Gerencia a troca automática de contratos para WIN e WDO (B3).
    """

    MESES_WIN = {2: 'G', 4: 'J', 6: 'M', 8: 'Q', 10: 'V', 12: 'Z'}
    MESES_WDO = {1: 'F', 2: 'G', 3: 'H', 4: 'J', 5: 'K', 6: 'M',
                 7: 'N', 8: 'Q', 9: 'U', 10: 'V', 11: 'X', 12: 'Z'}

    @staticmethod
    def obter_ativo_atual(prefixo):
        agora = datetime.now()
        ano = str(agora.year)[2:]
        mes = agora.month
        dia = agora.day

        if prefixo.upper() == "WIN":
            # WIN vence nos meses pares, na quarta próxima ao dia 15
            # Se estamos em mês ímpar, o contrato é o do próximo mês par
            if mes % 2 != 0:
                proximo_mes = mes + 1
                if proximo_mes > 12:
                    proximo_mes = 2
                    ano = str(agora.year + 1)[2:]
                codigo_mes = ContratoManager.MESES_WIN[proximo_mes]
            else:
                # Se estamos no mês par, verificamos se já passou o dia 15 (simplificado)
                # O ideal é calcular a quarta-feira, mas o dia 15 é a margem segura de liquidez
                if dia >= 15:
                    proximo_mes = mes + 2
                    if proximo_mes > 12:
                        proximo_mes = 2
                        ano = str(agora.year + 1)[2:]
                    codigo_mes = ContratoManager.MESES_WIN[proximo_mes]
                else:
                    codigo_mes = ContratoManager.MESES_WIN[mes]

            return f"WIN{codigo_mes}{ano}"

        elif prefixo.upper() == "WDO":
            # WDO vence no primeiro dia útil de cada mês.
            # Portanto, no dia 1 de Junho, já operamos o contrato de Julho (N).
            # Regra: sempre pegamos o código do PRÓXIMO mês.
            proximo_mes = mes + 1
            ano_venc = agora.year
            if proximo_mes > 12:
                proximo_mes = 1
                ano_venc += 1

            codigo_mes = ContratoManager.MESES_WDO[proximo_mes]
            ano_fmt = str(ano_venc)[2:]
            return f"WDO{codigo_mes}{ano_fmt}"

        elif prefixo.upper() == "BIT":
            # BIT (Bitcoin B3) - Vencimento Mensal (usa o mês atual)
            codigo_mes = ContratoManager.MESES_WDO[mes]
            return f"BIT{codigo_mes}{ano}"

        return prefixo # Retorna o original se não for WIN/WDO

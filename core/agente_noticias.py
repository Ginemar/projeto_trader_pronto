import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import pytz
import sqlite3
import os

class AgenteNoticias:
    def __init__(self, db_path="trader_ia.db"):
        self.bloqueio_ativo = False
        self.ultima_noticia = ""
        self.db_path = db_path
        self.noticias_pendentes = {} # {evento: preco_na_hora}

    def verificar_calendario(self, moeda="BRL"):
        """Consulta o calendário e prevê reação baseada no histórico."""
        if not mt5.initialize(): return {"permitido": True, "previsao": "NEUTRO"}

        # Verificação de segurança para versões antigas da biblioteca MT5
        if not hasattr(mt5, 'calendar_get'):
            return {"permitido": True, "previsao": "NEUTRO", "motivo": "Biblioteca MT5 desatualizada"}

        utc_from = datetime.now(pytz.utc) - timedelta(hours=1)
        utc_to = datetime.now(pytz.utc) + timedelta(hours=2)
        noticias = mt5.calendar_get(calendar_from=utc_from, calendar_to=utc_to)

        agora = datetime.now(pytz.utc)
        res = {"permitido": True, "previsao": "NEUTRO", "confianca": 0, "impacto": 0}

        if noticias:
            for n in noticias:
                if n.currency in [moeda, "USD"] and n.importance >= 2:
                    hora_noticia = datetime.fromtimestamp(n.time, pytz.utc)

                    # 1. Registro para aprendizado futuro
                    if abs((agora - hora_noticia).total_seconds()) < 60:
                        if n.event_name not in self.noticias_pendentes:
                            tick = mt5.symbol_info_tick("WIN$" if moeda=="BRL" else "WDO$")
                            if tick: self.noticias_pendentes[n.event_name] = {"preco": tick.last, "hora": agora}

                    # 2. Janela de Bloqueio/Previsão
                    if hora_noticia - timedelta(minutes=10) <= agora <= hora_noticia + timedelta(minutes=15):
                        previsao = self._consultar_historico_evento(n.event_name)
                        res = {
                            "permitido": n.importance < 3, # Bloqueia apenas 3 estrelas
                            "motivo": f"NOTÍCIA: {n.event_name}",
                            "previsao": previsao["direcao"],
                            "confianca": previsao["confianca"],
                            "impacto": n.importance
                        }
                        self.bloqueio_ativo = True
                        self.ultima_noticia = n.event_name
                        return res

        self.bloqueio_ativo = False
        # Se houver notícias passadas pendentes de fechar o ciclo de 15 min, processa
        self._processar_aprendizado()
        return res

    def _consultar_historico_evento(self, nome_evento):
        """Busca no SQL como o mercado reagiu a este evento específico no passado."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT direcao FROM reacao_noticias WHERE evento = ?", (nome_evento,))
            rows = cursor.fetchall()
            conn.close()

            if not rows or len(rows) < 2: return {"direcao": "NEUTRO", "confianca": 0}

            votos = [r[0] for r in rows]
            compras = votos.count("ALTA")
            vendas = votos.count("BAIXA")

            confianca = max(compras, vendas) / len(votos)
            direcao = "COMPRA" if compras > vendas else "VENDA"

            return {"direcao": direcao, "confianca": confianca}
        except:
            return {"direcao": "NEUTRO", "confianca": 0}

    def _processar_aprendizado(self):
        """Verifica se passaram 15 min da notícia e salva o resultado no banco."""
        agora = datetime.now(pytz.utc)
        eventos_para_remover = []

        for evento, dados in self.noticias_pendentes.items():
            if (agora - dados["hora"]).total_seconds() > 900: # 15 minutos depois
                tick = mt5.symbol_info_tick("WIN$")
                if tick:
                    variacao = tick.last - dados["preco"]
                    direcao = "ALTA" if variacao > 50 else ("BAIXA" if variacao < -50 else "NEUTRO")

                    # Salva no Banco de Dados
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO reacao_noticias (evento, variacao_pts, direcao, data)
                        VALUES (?, ?, ?, ?)
                    """, (evento, variacao, direcao, agora.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    eventos_para_remover.append(evento)

        for e in eventos_para_remover: del self.noticias_pendentes[e]

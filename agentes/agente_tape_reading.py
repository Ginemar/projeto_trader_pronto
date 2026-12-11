import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from core.microestrutura import Microestrutura

class AgenteTapeReading:
    """
    AGENTE TAPE READING (REFATORADO: FOCO NO BOOK DE OFERTAS)
    Analisa a intenção institucional via DOM (Book) e confirma com agressão.
    """
    def __init__(self):
        self.micro = Microestrutura()

    def analisar(self, ativo):
        """
        Realiza a leitura do 'Tape' priorizando o desequilíbrio do Book.
        """
        # 1. Coleta dados do BOOK (Intenção/Passivo - Prioridade 1)
        book = self.micro.analisar_book_liquidez(ativo)

        # 2. Coleta dados de AGRESSÃO (Executado/Ativo - Prioridade 2)
        fluxo = self.micro.fluxo_agressao(ativo)

        # 3. Métricas Complementares
        velocidade = self.micro.medir_velocidade_tape(ativo)
        imbalance = self.micro.analisar_imbalance_niveis(ativo)

        sinal = "NEUTRO"
        confianca = 0.4 # Base neutra reduzida
        motivo = "Aguardando Intenção Institucional"

        # --- LÓGICA CORE: O BOOK É A BÚSSOLA ---
        pressure = book.get("forca_pressao", 1.0)
        vies_book = book.get("vies", "NEUTRO")

        buy_pct = fluxo.get("buy_pct", 50.0)
        sell_pct = fluxo.get("sell_pct", 50.0)
        delta = fluxo.get("delta", 0)

        # Se houver um desequilíbrio claro no Book (> 1.5x de pressão)
        if vies_book != "NEUTRO" and pressure > 1.5:
            sinal = vies_book
            # Confiança escala com a pressão (1.5x -> 0.6 | 3.0x -> 0.75)
            confianca = min(0.85, 0.5 + (pressure / 10))
            motivo = f"Pressão no Book: {pressure}x para {vies_book}"

            # --- CONFIRMAÇÃO POR AGRESSÃO (O 'GATILHO') ---
            # Se o book quer subir e a agressão confirma
            if vies_book == "COMPRA" and buy_pct > 53:
                confianca += 0.10
                motivo += " + Fluxo Confirmando"
            elif vies_book == "VENDA" and sell_pct > 53:
                confianca += 0.10
                motivo += " + Fluxo Confirmando"

            # --- ESCORAS (Paredes de Lote como suporte/resistência) ---
            if vies_book == "COMPRA" and book.get("n_escoras_compra", 0) > book.get("n_escoras_venda", 0):
                confianca += 0.05
                motivo += " + Escoras na Compra"
            elif vies_book == "VENDA" and book.get("n_escoras_venda", 0) > book.get("n_escoras_compra", 0):
                confianca += 0.05
                motivo += " + Escoras na Venda"

        # --- ABSORÇÃO (Sinal de Reversão ou Continuação Forte) ---
        absorcao = fluxo.get("absorcao", False)
        if absorcao:
            if "VENDA" in absorcao: # Absorção de venda = Compradores absorvendo (Bullish)
                sinal, confianca = "COMPRA", 0.80
                motivo = "ABSORÇÃO DE VENDA (Compradores Passivos)"
            elif "COMPRA" in absorcao:
                sinal, confianca = "VENDA", 0.80
                motivo = "ABSORÇÃO DE COMPRA (Vendedores Passivos)"

        # --- VELOCIDADE E URGÊNCIA ---
        if velocidade > 15 and sinal != "NEUTRO":
            confianca = min(1.0, confianca + 0.10)
            motivo += " [URGÊNCIA NO TAPE]"

        # --- DIVERGÊNCIA (Alerta de Cansaço) ---
        divergencia = fluxo.get("divergencia", False)
        if divergencia and sinal != "NEUTRO":
            if ("BULLISH" in divergencia and sinal == "VENDA") or \
               ("BEARISH" in divergencia and sinal == "COMPRA"):
                confianca -= 0.20 # Penaliza se o sinal for contra a divergência detectada
                motivo += " (CUIDADO: Divergência detectada)"

        return {
            "sinal": sinal,
            "confianca": round(min(confianca, 1.0), 2),
            "motivo": motivo,
            "detalhes": {
                "delta": delta,
                "buy_pct": buy_pct,
                "sell_pct": sell_pct,
                "pressure": pressure,
                "velocidade": velocidade,
                "book": book
            }
        }

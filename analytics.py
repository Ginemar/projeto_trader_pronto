import sqlite3
import pandas as pd

# ==========================================
# CONECTAR
# ==========================================

conexao = sqlite3.connect(

    "trader_ia.db"

)

# ==========================================
# CARREGAR DADOS
# ==========================================

df = pd.read_sql(

    "SELECT * FROM operacoes",

    conexao

)

conexao.close()

# ==========================================
# SEM DADOS
# ==========================================

if df.empty:

    print("\n===================================")

    print("NENHUMA OPERAÇÃO NO BANCO")

    print("===================================")

    exit()

# ==========================================
# MÉTRICAS
# ==========================================

total = len(df)

wins = len(

    df[df["lucro"] > 0]

)

loss = len(

    df[df["lucro"] <= 0]

)

winrate = (wins / total) * 100

lucro_total = df["lucro"].sum()

gain_total = df[df["lucro"] > 0]["lucro"].sum()

loss_total = df[df["lucro"] < 0]["lucro"].sum()

# ==========================================
# PAYOFF
# ==========================================

media_gain = 0

media_loss = 0

payoff = 0

if wins > 0:

    media_gain = gain_total / wins

if loss > 0:

    media_loss = abs(

        loss_total / loss

    )

if media_loss > 0:

    payoff = media_gain / media_loss

# ==========================================
# RESULTADOS
# ==========================================

print("\n===================================")

print("ANALYTICS TRADER IA")

print("===================================")

print("TOTAL TRADES:", total)

print("WINS:", wins)

print("LOSSES:", loss)

print(f"WINRATE: {winrate:.2f}%")

print(f"LUCRO TOTAL: {lucro_total:.2f}")

print(f"GAIN TOTAL: {gain_total:.2f}")

print(f"LOSS TOTAL: {loss_total:.2f}")

print(f"PAYOFF: {payoff:.2f}")

print("===================================")
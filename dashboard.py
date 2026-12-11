# ==========================================
# ARQUIVO: dashboard.py (VERSÃO DEFINITIVA PRO)
# ==========================================
import sqlite3
import json
import os
import pandas as pd
import sys
from flask import Flask, request, redirect
from core.estado_manager import EstadoManager

app = Flask(__name__)

def carregar_config():
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))

    caminho = os.path.join(base_path, "configuracoes.json")

    # Configuração padrão (garante que os 3 ativos existam)
    default_config = {
        "ativos_disponiveis": {
            "WIN": {"habilitado": False, "tipo": "AUTO_WIN"},
            "WDO": {"habilitado": False, "tipo": "AUTO_WDO"},
            "BIT": {"habilitado": False, "tipo": "AUTO_BIT"}
        }
    }

    if os.path.exists(caminho):
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # Merge: garante que se o arquivo for antigo, o BIT seja adicionado
                if "ativos_disponiveis" not in config:
                    config["ativos_disponiveis"] = default_config["ativos_disponiveis"]
                else:
                    for ativo, padrao in default_config["ativos_disponiveis"].items():
                        if ativo not in config["ativos_disponiveis"]:
                            config["ativos_disponiveis"][ativo] = padrao
                return config
        except:
            pass
    return default_config

def inicializar_banco():
    if getattr(sys, 'frozen', False):
        db_path = os.path.join(os.path.dirname(sys.executable), "trader_ia.db")
    else:
        db_path = "trader_ia.db"
    conexao = sqlite3.connect(db_path)
    cursor = conexao.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS operacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT, ativo TEXT, tipo TEXT, volume REAL,
            preco REAL, stop REAL, take REAL, lucro REAL, setup TEXT,
            ticket INTEGER DEFAULT 0
        )
    """)
    conexao.commit()
    conexao.close()

def salvar_config(config):
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    caminho = os.path.join(base_path, "configuracoes.json")
    with open(caminho, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=4)

def calcular_metricas(df):
    if df.empty:
        return {"total": 0, "compras": 0, "vendas": 0, "winrate": 0, "lucro_total": 0}
    total = len(df)
    compras = len(df[df["tipo"] == "COMPRA"])
    vendas = len(df[df["tipo"] == "VENDA"])
    wins = len(df[df["lucro"] > 0])
    winrate = (wins / total) * 100 if total > 0 else 0
    lucro_total = df["lucro"].sum()
    return {"total": total, "compras": compras, "vendas": vendas, "winrate": round(winrate, 2), "lucro_total": round(lucro_total, 2)}

@app.route("/toggle/<ativo>")
def toggle_ativo(ativo):
    config = carregar_config()
    if "ativos_disponiveis" in config and ativo in config["ativos_disponiveis"]:
        config["ativos_disponiveis"][ativo]["habilitado"] = not config["ativos_disponiveis"][ativo]["habilitado"]
        salvar_config(config)
    return redirect("/")

@app.route("/shutdown")
def shutdown():
    print("[SISTEMA] Encerrando por comando do Dashboard...")
    # Mata o processo atual (robô + dashboard)
    os._exit(0)
    return "Sistema Encerrado com Sucesso"

@app.route("/")
def home():
    f_tipo = request.args.get('tipo', 'TODOS')
    f_res = request.args.get('res', 'TODOS')
    f_data = request.args.get('data', pd.Timestamp.now().strftime('%Y-%m-%d'))

    estado = EstadoManager.carregar()
    config = carregar_config()

    if getattr(sys, 'frozen', False):
        db_path = os.path.join(os.path.dirname(sys.executable), "trader_ia.db")
    else:
        db_path = "trader_ia.db"

    conexao = sqlite3.connect(db_path)
    query = "SELECT * FROM operacoes WHERE 1=1"
    if f_tipo != 'TODOS': query += f" AND tipo = '{f_tipo}'"
    if f_res == 'GAIN': query += " AND lucro > 0"
    if f_res == 'LOSS': query += " AND lucro <= 0"
    if f_data: query += f" AND data LIKE '{f_data}%'"
    query += " ORDER BY id DESC"

    try: df = pd.read_sql(query, conexao)
    except: df = pd.DataFrame()
    conexao.close()

    # Formatação de Dinheiro para a tabela
    if not df.empty and 'lucro' in df.columns:
        df_exibicao = df.copy()
        def formatar_lucro(valor):
            try:
                if valor is None or pd.isna(valor): return "PENDENTE"
                if valor == 0: return "PENDENTE"
                return f"R$ {valor:,.2f}"
            except:
                return "ERR"
        df_exibicao['lucro_formatado'] = df_exibicao['lucro'].apply(formatar_lucro)
    else:
        df_exibicao = df

    metricas = calcular_metricas(df)

    # Telemetria do novo núcleo adaptativo do WIN.
    ia_win = estado.get("ia_ativos", {}).get("WIN", {})
    prob_alta = float(ia_win.get("prob_alta", 50.0))
    prob_baixa = float(ia_win.get("prob_baixa", 50.0))
    amostras_ia = int(ia_win.get("amostras_aprendidas", 0))
    modelo_pronto = bool(ia_win.get("aprendizado_pronto", False))
    metricas_ia = ia_win.get("metricas_aprendizado", {})
    execucao_automatica = bool(config.get("aprendizado_ia", {}).get("operar_automaticamente", False))
    estado_ia = "MODELO COM AMOSTRAS" if modelo_pronto else "EM APRENDIZAGEM"

    # Botões de Controle de Ativos
    controles_html = ""
    for nome, dados in config.get("ativos_disponiveis", {}).items():
        cor = "#22c55e" if dados.get("habilitado") else "#ef4444"
        texto = "ON" if dados.get("habilitado") else "OFF"
        controles_html += f'<a href="/toggle/{nome}" style="background:{cor}; color:white; padding:10px 15px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:12px; margin-left:10px; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">{nome}: {texto}</a>'

    # Botão de Desligar Geral (Shutdown)
    btn_sair = '<a href="/shutdown" onclick="return confirm(\'⚠️ ATENÇÃO: Isso encerrará o Robô e o Dashboard imediatamente. Continuar?\')" style="background:#dc2626; color:white; padding:10px 20px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:12px; margin-left:15px; box-shadow: 0 4px 15px rgba(220, 38, 38, 0.3);">FECHAR SISTEMA</a>'

    # Estilo de Status
    c_status = "#38bdf8"
    status_atual = estado.get("status", "OFFLINE")
    if status_atual and "ERRO" in str(status_atual): c_status = "#ef4444"
    elif status_atual and "ANALISANDO" in str(status_atual): c_status = "#22c55e"

    html = f"""
    <!DOCTYPE html>
    <html lang="pt-br">
    <head>
        <title>TRADER IA PRO</title>
        <meta charset="utf-8">
        <meta http-equiv="refresh" content="5">
        <style>
            :root {{ --bg: #020617; --card: #0f172a; --accent: #38bdf8; --success: #22c55e; --danger: #ef4444; }}
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{ background: var(--bg); color: white; font-family: 'Segoe UI', sans-serif; padding: 30px; line-height: 1.6; }}
            .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 30px; }}
            .card-stats {{ background: var(--card); padding: 25px; border-radius: 15px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; border-bottom: 4px solid var(--accent); box-shadow: 0 10px 25px rgba(0,0,0,0.3); margin-bottom: 30px; }}
            .ai-card {{ background: var(--card); padding: 22px; border-radius: 15px; display: grid; grid-template-columns: repeat(5, 1fr); gap: 18px; border-bottom: 4px solid #8b5cf6; box-shadow: 0 10px 25px rgba(0,0,0,0.3); margin: -10px 0 30px; }}
            .ai-card .stat-item h2 {{ font-size: 1.45rem; }}
            @media (max-width: 900px) {{ .ai-card {{ grid-template-columns: repeat(2, 1fr); }} }}
            .stat-item p {{ color: #94a3b8; font-size: 0.8rem; text-transform: uppercase; margin-bottom: 5px; letter-spacing: 1px; }}
            .stat-item h2 {{ font-size: 1.8rem; }}

            .filter-bar {{ background: #1e293b; padding: 20px; border-radius: 12px; margin-bottom: 25px; display: flex; gap: 15px; align-items: center; flex-wrap: wrap; }}
            input, select {{ background: var(--bg); color: white; border: 1px solid #334155; padding: 10px; border-radius: 8px; outline: none; }}
            .btn-filter {{ background: var(--accent); color: #020617; border: none; padding: 10px 25px; border-radius: 8px; font-weight: bold; cursor: pointer; transition: 0.2s; }}
            .btn-filter:hover {{ opacity: 0.8; transform: translateY(-2px); }}

            .table-container {{ background: var(--card); border-radius: 15px; overflow: hidden; box-shadow: 0 10px 25px rgba(0,0,0,0.2); flex: 2; }}
            .chat-container {{ background: var(--card); border-radius: 15px; padding: 20px; box-shadow: 0 10px 25px rgba(0,0,0,0.2); flex: 1; display: flex; flex-direction: column; max-height: 500px; }}
            .chat-messages {{ flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding-right: 10px; }}
            .msg {{ padding: 10px 15px; border-radius: 10px; font-size: 0.85rem; max-width: 90%; }}
            .msg-ia {{ background: #1e293b; border-left: 4px solid var(--accent); align-self: flex-start; }}
            .main-content {{ display: flex; gap: 25px; margin-bottom: 30px; }}

            table {{ width: 100%; border-collapse: collapse; }}
            th {{ background: #1e293b; color: #94a3b8; padding: 15px; text-align: left; font-size: 0.9rem; }}
            td {{ padding: 15px; border-bottom: 1px solid #1e293b; font-size: 0.95rem; }}
            .gain {{ color: var(--success); font-weight: bold; }}
            .loss {{ color: var(--danger); font-weight: bold; }}
            .pending {{ color: #94a3b8; font-style: italic; }}
            
            .row-open {{ background: rgba(56, 189, 248, 0.1) !important; border-left: 4px solid var(--accent); animation: pulse 2s infinite; }}
            @keyframes pulse {{
                0% {{ background: rgba(56, 189, 248, 0.05); }}
                50% {{ background: rgba(56, 189, 248, 0.15); }}
                100% {{ background: rgba(56, 189, 248, 0.05); }}
            }}
            .badge-open {{ background: var(--accent); color: #020617; padding: 2px 8px; border-radius: 4px; font-size: 0.7rem; font-weight: bold; margin-left: 8px; }}

            .footer-info {{ margin-top: 20px; color: #475569; font-size: 0.75rem; text-align: right; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>TRADER IA <span style="color:var(--accent)">PRO</span></h1>
            <div style="display:flex; align-items:center;">
                {controles_html}
                {btn_sair}
            </div>
        </div>

        <div class="card-stats">
            <div class="stat-item"><p>Motor Status</p><h2 style="color:{c_status}">{estado.get("status", "OFFLINE")}</h2></div>
            <div class="stat-item"><p>Resultado Hoje</p><h2 style="color:{'var(--success)' if metricas.get('lucro_total', 0) >= 0 else 'var(--danger)'}">R$ {metricas.get("lucro_total", 0)}</h2></div>
            <div class="stat-item"><p>Win Rate</p><h2>{metricas.get("winrate", 0)}%</h2></div>
            <div class="stat-item"><p>Saldo/Equity</p><h2 style="color:var(--accent)">R$ {estado.get("equity", 0):,.2f}</h2></div>
        </div>

        <div class="ai-card">
            <div class="stat-item"><p>Probabilidade de alta</p><h2 style="color:var(--success)">{prob_alta:.1f}%</h2></div>
            <div class="stat-item"><p>Probabilidade de baixa</p><h2 style="color:var(--danger)">{prob_baixa:.1f}%</h2></div>
            <div class="stat-item"><p>Amostras aprendidas</p><h2>{amostras_ia}</h2></div>
            <div class="stat-item"><p>Estado do modelo</p><h2 style="font-size:1rem;color:var(--accent)">{estado_ia}</h2></div>
            <div class="stat-item"><p>Execução automática</p><h2 style="font-size:1rem;color:{'var(--success)' if execucao_automatica else 'var(--danger)'}">{'HABILITADA' if execucao_automatica else 'DESLIGADA'}</h2></div>
            <div class="stat-item"><p>Direção atual</p><h2>{ia_win.get('sinal', 'NEUTRO')}</h2></div>
            <div class="stat-item"><p>Brier score</p><h2>{metricas_ia.get('brier_score', '—')}</h2></div>
            <div class="stat-item"><p>Precisão direcional</p><h2>{(float(metricas_ia.get('directional_accuracy', 0)) * 100):.1f}%</h2></div>
            <div class="stat-item"><p>Horizonte</p><h2>{ia_win.get('horizonte_velas', 5)} velas</h2></div>
        </div>

        <form class="filter-bar" method="GET">
            <div style="display:flex; align-items:center; gap:10px;">📅 Data: <input type="date" name="data" value="{f_data}"></div>
            <select name="tipo">
                <option value="TODOS" {'selected' if f_tipo=='TODOS' else ''}>Todos Tipos</option>
                <option value="COMPRA" {'selected' if f_tipo=='COMPRA' else ''}>Apenas Compras</option>
                <option value="VENDA" {'selected' if f_tipo=='VENDA' else ''}>Apenas Vendas</option>
            </select>
            <select name="res">
                <option value="TODOS" {'selected' if f_res=='TODOS' else ''}>Todos Resultados</option>
                <option value="GAIN" {'selected' if f_res=='GAIN' else ''}>Apenas Ganhos (Gain)</option>
                <option value="LOSS" {'selected' if f_res=='LOSS' else ''}>Apenas Perdas (Loss)</option>
            </select>
            <button type="submit" class="btn-filter">FILTRAR OPERAÇÕES</button>
            <a href="/" style="color:#94a3b8; text-decoration:none; font-size:0.8rem; margin-left:10px;">Limpar</a>
        </form>

        <div class="main-content">
            <div class="table-container">
                <h3 style="padding: 15px; background: #1e293b; font-size: 1rem; border-bottom: 1px solid #334155;">📋 OPERAÇÕES DO DIA / FILTRADAS</h3>
                <table>
                    <thead><tr><th>Data/Hora</th><th>Ativo</th><th>Tipo</th><th>Entrada</th><th>Lucro (R$)</th><th>Status/Setup</th></tr></thead>
                    <tbody>
                        {"".join([
                            f"<tr class='{'row-open' if r.get('ticket') in estado.get('tickets_abertos', []) else ''}'>"
                            f"<td>{r.get('data', 'N/A')}</td>"
                            f"<td>{r.get('ativo', 'N/A')}</td>"
                            f"<td class='{'gain' if r.get('tipo')=='COMPRA' else 'loss'}'>{r.get('tipo', 'N/A')}</td>"
                            f"<td>{r.get('preco', 0)}</td>"
                            f"<td class='{'gain' if (r.get('lucro') or 0)>0 else ('loss' if (r.get('lucro') or 0)<0 else 'pending')}'>{r.get('lucro_formatado', r.get('lucro', 'PENDENTE'))}</td>"
                            f"<td>{r.get('setup', 'N/A')} {'<span class=\"badge-open\">ABERTA</span>' if r.get('ticket') in estado.get('tickets_abertos', []) else ''}</td>"
                            f"</tr>" 
                            for _, r in df_exibicao.iterrows()
                        ]) if not df_exibicao.empty else "<tr><td colspan='6' style='text-align:center; padding:50px; color:#475569;'>Nenhum trade encontrado para este filtro.</td></tr>"}
                    </tbody>
                </table>
            </div>

            <div class="chat-container">
                <h3 style="margin-bottom:15px; font-size:1rem; color:var(--accent);">CONVERSA COM A IA</h3>
                <div class="chat-messages">
                    {"".join([f'<div class="msg msg-ia"><b>Robô:</b> {m}</div>' for m in estado.get("mensagens_ia", [])]) if estado.get("mensagens_ia") else '<div style="color:#475569; text-align:center; margin-top:50px;">Aguardando sinalizações do mercado...</div>'}
                </div>
            </div>
        </div>

        <div class="footer-info">
            Sincronizado via MT5 | Última Atualização Servidor: {estado.get("ultima_atualizacao", "N/A")} |
            Horário Local: <span id="clock" style="color:var(--accent); font-weight:bold;">--:--:--</span>
        </div>

        <script>
            function updateClock() {{
                const now = new Date();
                const time = now.getHours().toString().padStart(2, '0') + ":" +
                             now.getMinutes().toString().padStart(2, '0') + ":" +
                             now.getSeconds().toString().padStart(2, '0');
                document.getElementById('clock').textContent = time;
            }}
            setInterval(updateClock, 1000);
            updateClock();
        </script>
    </body>
    </html>
    """
    return html

if __name__ == "__main__":
    inicializar_banco()
    app.run(host="127.0.0.1", port=5000)

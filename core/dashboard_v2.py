import sqlite3
import json
import os
import pandas as pd
import numpy as np
import MetaTrader5 as mt5
from flask import Flask, render_template_string, request, redirect, jsonify
from core.estado_manager import EstadoManager
from core.ativos import ContratoManager
import sys
import webbrowser
from threading import Timer

app = Flask(__name__)

# --- HELPERS DE CAMINHO ---
def get_base_path():
    if getattr(sys, 'frozen', False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_full_path(name): return os.path.join(get_base_path(), name)

DB_TRADER = get_full_path("trader_ia.db")
DB_KNOWLEDGE = get_full_path("knowledge_base.db")
CONFIG_PATH = get_full_path("configuracoes.json")

# --- FUNÇÕES ANALÍTICAS ---
def query_db(db_path, query, params=()):
    try:
        conn = sqlite3.connect(db_path, timeout=10)
        df = pd.read_sql(query, conn, params=params)
        conn.close()
        return df
    except: return pd.DataFrame()

def calcular_drawdown(lucros):
    if not lucros: return 0
    try:
        lucros = [float(x) for x in lucros if x is not None]
        cum_sum = np.cumsum(lucros)
        pico = np.maximum.accumulate(cum_sum)
        pico[pico == 0] = 1e-6
        return round(np.max((pico - cum_sum) / pico) * 100, 2)
    except: return 0

@app.route("/toggle/<ativo>")
def toggle_ativo(ativo):
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f: config = json.load(f)
            if ativo in config.get("ativos_disponiveis", {}):
                config["ativos_disponiveis"][ativo]["habilitado"] = not config["ativos_disponiveis"][ativo].get("habilitado", False)
                with open(CONFIG_PATH, 'w', encoding='utf-8') as f: json.dump(config, f, indent=4)
        except: pass
    return redirect("/")

@app.route("/set_balance", methods=["POST"])
def set_balance():
    try:
        novo_saldo = request.form.get("saldo", "0")
        usar_manual = request.form.get("usar_manual") == "on"
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f: config = json.load(f)
            if "gestao_risco" not in config: config["gestao_risco"] = {}
            config["gestao_risco"]["saldo_manual"] = float(novo_saldo)
            config["gestao_risco"]["usar_saldo_manual"] = usar_manual
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f: json.dump(config, f, indent=4)
    except: pass
    return redirect("/")

@app.route("/")
def home():
    # --- 1. INICIALIZAÇÃO DE SEGURANÇA ---
    equity = 0; lucro_dia = 0; winrate = 0; dd = 0; total_trades = 0
    login_atual = 0; tipo_conta = "DEMO"; moeda = "R$"
    posicoes_abertas = []; mensagens_ia = []
    config_ativos = {}; ia_ativos = {}; telemetria = {}; lotes_config = {}
    best_setup = "N/A"; performance_horarios = []
    ultima_att = "--:--:--"

    # Config de Banca
    saldo_exibir = 0; usar_manual = False

    sentinela_data = {"status": "VIGILÂNCIA", "protecao": "0.00", "risco": "BAIXO"}
    catalisador_data = {"fator": "1.0x", "oportunidades": 0, "ajuste": "NEUTRO"}
    todos_agentes = ["WIN", "WDO", "EURUSD", "BIT"]

    try:
        estado = EstadoManager.carregar()
        equity = round(estado.get('equity', 0), 2)
        lucro_dia = round(estado.get('lucro_dia', 0), 2)
        mensagens_ia = estado.get("mensagens_ia", [])
        login_atual = estado.get('conta_login', 0)
        tipo_conta = estado.get('tipo_conta', 'DEMO')
        ultima_att = estado.get('ultima_atualizacao', '--:--:--')
        ia_ativos = estado.get("ia_ativos", {})
        telemetria = estado.get("telemetria_agentes", {})

        sentinela_data = estado.get("sentinela", sentinela_data)
        catalisador_data = estado.get("catalisador", catalisador_data)

        ativo_tela = str(estado.get('ativo', '')).upper()
        moeda = "$" if any(x in ativo_tela for x in ["EUR", "GBP", "USD", "BIT"]) else "R$"

        # Carrega Config
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f: config_json = json.load(f)
            config_ativos = {k: v.get("habilitado") for k, v in config_json.get("ativos_disponiveis", {}).items()}
            lotes_config = {k: v.get("max_lote", 1.0) for k, v in config_json.get("parametros_ativos", {}).items()}

            # Dados da Banca Manual
            gestao = config_json.get("gestao_risco", {})
            usar_manual = gestao.get("usar_saldo_manual", False)
            saldo_exibir = gestao.get("saldo_manual", equity)

        df_trades = query_db(DB_TRADER, "SELECT lucro FROM operacoes WHERE lucro != 0 AND conta = ?", params=(login_atual,))
        if not df_trades.empty:
            total_trades = len(df_trades)
            winrate = round((len(df_trades[df_trades['lucro'] > 0]) / total_trades * 100), 1)
            dd = calcular_drawdown(df_trades['lucro'].tolist())

        df_best = query_db(DB_TRADER, "SELECT setup_name FROM best_setups ORDER BY score DESC LIMIT 1")
        if not df_best.empty: best_setup = df_best['setup_name'].iloc[0]

        df_h = query_db(DB_KNOWLEDGE, "SELECT janela_horaria, winrate FROM performance_horaria ORDER BY winrate DESC LIMIT 3")
        if not df_h.empty: performance_horarios = df_h.to_dict('records')

        if mt5.initialize():
            pos = mt5.positions_get()
            if pos:
                for p in pos:
                    posicoes_abertas.append({"ativo": p.symbol, "tipo": "COMPRA" if p.type == mt5.POSITION_TYPE_BUY else "VENDA", "lote": p.volume, "lucro": round(p.profit + p.swap, 2)})

        # --- TEMPLATE MASTER ---
        template = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>TRADER IA HUNTER - CENTRAL ELITE</title>
            <meta charset="utf-8"><meta http-equiv="refresh" content="5">
            <style>
                :root { --bg: #020617; --card: #0f172a; --accent: #38bdf8; --success: #22c55e; --danger: #ef4444; --text: #f8fafc; --panel: #1e293b; --intel: #8b5cf6; }
                body { background: var(--bg); color: var(--text); font-family: 'Inter', sans-serif; margin: 0; padding: 10px; }
                .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; background: var(--card); padding: 12px 20px; border-radius: 12px; border: 1px solid var(--panel); }
                .grid-top { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-bottom: 15px; }
                .stat-box { background: var(--card); padding: 12px; border-radius: 10px; border-left: 4px solid var(--accent); }
                .stat-box h3 { font-size: 0.65rem; color: #94a3b8; text-transform: uppercase; margin: 0; }
                .stat-box p { font-size: 1.2rem; font-weight: bold; margin: 3px 0 0 0; }

                .main-layout { display: grid; grid-template-columns: 2.5fr 1fr; gap: 15px; }

                .agent-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
                .agent-card { background: var(--card); border-radius: 12px; border: 1px solid var(--panel); overflow: hidden; margin-bottom: 15px; }
                .agent-header { background: var(--panel); padding: 10px 15px; display: flex; justify-content: space-between; align-items: center; }
                .agent-body { padding: 12px; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
                .agent-section { background: rgba(0,0,0,0.2); padding: 10px; border-radius: 8px; border: 1px solid #334155; }
                .agent-section h4 { margin: 0 0 8px 0; font-size: 0.75rem; color: var(--accent); border-bottom: 1px solid #334155; padding-bottom: 3px; }

                .intel-panel { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-bottom: 15px; }
                .intel-box { background: linear-gradient(145deg, #0f172a, #1e293b); border: 1px solid var(--intel); padding: 12px; border-radius: 12px; }

                .info-row { display: flex; justify-content: space-between; font-size: 0.8rem; margin-bottom: 4px; }
                .gauge-bar { height: 6px; background: #334155; border-radius: 3px; margin-top: 5px; overflow: hidden; }
                .gauge-fill { height: 100%; transition: 0.5s; }

                .table-pos { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
                .table-pos th { text-align: left; color: #64748b; padding: 6px; border-bottom: 1px solid #1e293b; }
                .table-pos td { padding: 6px; border-bottom: 1px solid #1e293b; }

                .log-container { max-height: 250px; overflow-y: auto; background: #000; padding: 10px; border-radius: 8px; font-family: monospace; font-size: 0.65rem; color: #10b981; }
                .profit { color: var(--success); } .loss { color: var(--danger); } .highlight { color: var(--accent); }
                .btn-toggle { padding: 4px 8px; border-radius: 4px; text-decoration: none; font-size: 0.65rem; font-weight: bold; color: white; }
                .input-banca { background:var(--bg); color:white; border:1px solid var(--panel); padding:8px; border-radius:4px; font-size:0.9rem; font-weight:bold; width: 100%; box-sizing: border-box; }
                .btn-save { background:var(--accent); color:var(--bg); border:none; padding:10px; border-radius:6px; font-weight:bold; cursor:pointer; width: 100%; margin-top: 10px; }
            </style>
        </head>
        <body>
            <div class="header">
                <div style="display:flex; align-items:center; gap:12px;">
                    <div style="background:var(--intel); padding: 4px 10px; border-radius: 6px; font-weight: bold; font-size: 0.65rem;">SISTEMA HUNTER v3.2</div>
                    <h1 style="margin:0; font-size:1.2rem;">{{ tipo_conta }} | <span class="highlight">{{ login }}</span></h1>
                </div>
                <div style="display:flex; gap:6px;">
                    {% for at, st in config_ativos.items() %}
                        <a href="/toggle/{{ at }}" class="btn-toggle" style="background: {{ 'var(--success)' if st else 'var(--panel)' }};">{{ at }}</a>
                    {% endfor %}
                </div>
            </div>

            <div class="grid-top">
                <div class="stat-box"><h3>Equity Real</h3><p>{{ moeda }} {{ equity }}</p></div>
                <div class="stat-box" style="border-left-color: var(--success);"><h3>Lucro Hoje</h3><p class="{{ 'profit' if lucro_dia >= 0 else 'loss' }}">{{ moeda }} {{ lucro_dia }}</p></div>
                <div class="stat-box"><h3>Win Rate</h3><p>{{ winrate }}%</p></div>
                <div class="stat-box" style="border-left-color: var(--danger);"><h3>Drawdown</h3><p>{{ dd }}%</p></div>
                <div class="stat-box" style="border-left-color: #fbbf24;"><h3>MT5 Sinc</h3><p style="font-size:0.9rem;">{{ ultima_att }}</p></div>
            </div>

            <div class="main-layout">
                <div class="left-col">
                    <div class="intel-panel">
                        <div class="intel-box">
                            <h3 style="margin:0 0 8px 0; font-size:0.75rem; color:var(--intel);">🛡️ AGENTE SENTINELA</h3>
                            <div class="info-row"><span>Status:</span><b class="profit">{{ sentinela.status }}</b></div>
                            <div class="info-row"><span>Proteção Ativa:</span><span>{{ moeda }} {{ sentinela.protecao }}</span></div>
                            <div class="info-row"><span>Risco de Tese:</span><b class="highlight">{{ sentinela.risco }}</b></div>
                        </div>
                        <div class="intel-box" style="border-color: #fbbf24;">
                            <h3 style="margin:0 0 8px 0; font-size:0.75rem; color:#fbbf24;">🚀 AGENTE CATALISADOR</h3>
                            <div class="info-row"><span>Agressividade:</span><b class="profit">{{ catalisador.fator }}</b></div>
                            <div class="info-row"><span>Oportunidades Missed:</span><span>{{ catalisador.oportunidades }}</span></div>
                            <div class="info-row"><span>Estado Filtros:</span><b class="highlight">{{ catalisador.ajuste }}</b></div>
                        </div>
                    </div>

                    <div class="agent-grid">
                        {% for ativo in todos_agentes %}
                        {% set tel = telemetria.get(ativo, {}) %}
                        {% set ia = ia_ativos.get(ativo, {"prob": 0, "sinal": "NEUTRO"}) %}
                        <div class="agent-card">
                            <div class="agent-header">
                                <b style="font-size:0.85rem;">MÓDULO: <span class="highlight">{{ ativo }}</span></b>
                                <span style="font-size:0.65rem; color:#94a3b8;">Fluxo: {{ tel.get('buy_pct', 50) }}%</span>
                            </div>
                            <div class="agent-body">
                                <div>
                                    <div class="agent-section">
                                        <h4>IA ADAPTATIVA</h4>
                                        <div class="info-row"><span>Sinal aprendido:</span><b class="{{ 'profit' if ia.sinal == 'COMPRA' else ('loss' if ia.sinal == 'VENDA' else '') }}">{{ ia.sinal }}</b></div>
                                        <div class="info-row"><span>Prob. alta:</span><span>{{ ia.get('prob_alta', 50) }}%</span></div>
                                        <div class="info-row"><span>Prob. baixa:</span><span>{{ ia.get('prob_baixa', 50) }}%</span></div>
                                        <div class="info-row"><span>Amostras:</span><span>{{ ia.get('amostras_aprendidas', 0) }}</span></div>
                                        <div class="info-row"><span>Modelo:</span><span>{{ 'PRONTO' if ia.get('aprendizado_pronto', false) else 'APRENDENDO' }}</span></div>
                                        <div class="info-row"><span>Auto execução:</span><b class="{{ 'profit' if ia.get('execucao_automatica', false) else 'loss' }}">{{ 'LIGADA' if ia.get('execucao_automatica', false) else 'DESLIGADA' }}</b></div>
                                        <div class="gauge-bar"><div class="gauge-fill" style="width: {{ ia.prob }}%; background: {{ 'var(--success)' if ia.sinal == 'COMPRA' else ('var(--danger)' if ia.sinal == 'VENDA' else 'var(--accent)') }}"></div></div>
                                    </div>
                                    <div class="agent-section" style="margin-top:10px;">
                                        <h4>MICROESTRUTURA</h4>
                                        <div class="info-row"><span>Delta:</span><span>{{ tel.get('delta', 0) }}</span></div>
                                        <div class="info-row"><span>Absorção:</span><span>{{ 'SIM' if tel.get('absorcao') else 'NÃO' }}</span></div>
                                    </div>
                                </div>
                                <div>
                                    <div class="agent-section">
                                        <h4>SUPERVISOR</h4>
                                        <div class="info-row"><span>Direção:</span><b class="highlight">{{ tel.get('direcao_final', '---') }}</b></div>
                                        <div class="info-row"><span>Score:</span><span>{{ tel.get('supervisor_score', 0) }}</span></div>
                                    </div>
                                    <div class="agent-section" style="margin-top:10px;">
                                        <h4>INSTITUCIONAL</h4>
                                        <div class="info-row"><span>Regime:</span><b class="highlight">{{ tel.get('regime', '---') }}</b></div>
                                        <div class="info-row"><span>VWAP Dist:</span><span>{{ tel.get('dist_vwap', 0) }}</span></div>
                                    </div>
                                </div>
                            </div>
                        </div>
                        {% endfor %}
                    </div>
                </div>

                <div class="right-col">
                    <!-- PAINEL DE BANCA NO TOPO DA COLUNA DIREITA -->
                    <div class="agent-card" style="border-color:var(--accent); background: linear-gradient(180deg, #0f172a, #020617);">
                        <div class="agent-header"><b>🏦 BANCA OPERACIONAL</b></div>
                        <div style="padding:15px;">
                            <form action="/set_balance" method="POST">
                                <div class="info-row" style="margin-bottom:8px;"><span>Configurar Saldo:</span></div>
                                <input type="number" step="0.01" name="saldo" value="{{ saldo_exibir }}" class="input-banca">
                                <label style="font-size:0.8rem; display:flex; align-items:center; gap:8px; cursor:pointer; margin-top:12px;">
                                    <input type="checkbox" name="usar_manual" {{ 'checked' if usar_manual else '' }}>
                                    <b>Usar Saldo Manual</b>
                                </label>
                                <button type="submit" class="btn-save">ATUALIZAR BANCA</button>
                            </form>
                            {% if usar_manual %}
                                <p style="font-size:0.65rem; color:var(--success); text-align:center; margin-top:10px; font-weight:bold;">● MODO MANUAL ATIVO</p>
                            {% else %}
                                <p style="font-size:0.65rem; color:#64748b; text-align:center; margin-top:10px;">○ LENDO SALDO MT5</p>
                            {% endif %}
                        </div>
                    </div>

                    <div class="agent-card">
                        <div class="agent-header"><b>ORDENS ATIVAS</b></div>
                        <div style="padding:10px;">
                            <table class="table-pos">
                                <thead><tr><th>Ativo</th><th>Lote</th><th>PNL</th></tr></thead>
                                <tbody>
                                    {% for p in posicoes %}
                                        <tr class="{{ 'profit' if p.lucro >= 0 else 'loss' }}">
                                            <td>{{ p.ativo }}</td><td>{{ p.lote }}</td><td>{{ moeda }} {{ p.lucro }}</td>
                                        </tr>
                                    {% endfor %}
                                    {% if not posicoes %}<tr><td colspan="3" style="text-align:center; padding:10px; color:#64748b;">Nenhuma ordem</td></tr>{% endif %}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    <div class="agent-card">
                        <div class="agent-header"><b>LOG DE INTELIGÊNCIA IA</b></div>
                        <div style="padding:10px;"><div class="log-container">{% for m in logs %}<div>{{ m }}</div>{% endfor %}</div></div>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

        return render_template_string(template,
            equity=equity, lucro_dia=lucro_dia, winrate=winrate, dd=dd, login=login_atual,
            tipo_conta=tipo_conta, moeda=moeda, config_ativos=config_ativos, lotes_config=lotes_config,
            todos_agentes=todos_agentes, ia_ativos=ia_ativos, telemetria=telemetria,
            posicoes=posicoes_abertas, logs=mensagens_ia, best_setup=best_setup,
            horarios=performance_horarios, sentinela=sentinela_data, catalisador=catalisador_data,
            saldo_exibir=saldo_exibir, usar_manual=usar_manual, ultima_att=ultima_att
        )
    except Exception as e:
        import traceback
        return f"<h1>Erro Fatal</h1><pre>{traceback.format_exc()}</pre>", 500

if __name__ == "__main__":
    import logging
    log = logging.getLogger('werkzeug'); log.setLevel(logging.ERROR)
    Timer(2, lambda: webbrowser.open("http://127.0.0.1:5001")).start()
    app.run(host="0.0.0.0", port=5001, debug=False, use_reloader=False)

from flask import Flask, render_template_string, jsonify, request
from core.backtest_manager import backtest_singleton
import threading
from datetime import datetime, timedelta

app = Flask(__name__)

@app.route("/")
def index():
    data_fim = datetime.now().strftime('%Y-%m-%d')
    data_inicio = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

    template = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>HUNTER IA - BACKTEST v2.1</title>
        <meta charset="utf-8">
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            :root { --bg: #020617; --card: #0f172a; --accent: #8b5cf6; --success: #22c55e; --danger: #ef4444; --text: #f8fafc; --panel: #1e293b; }
            body { background: var(--bg); color: var(--text); font-family: 'Inter', sans-serif; margin: 0; padding: 20px; }
            .container { max-width: 1300px; margin: 0 auto; }
            .header { display: grid; grid-template-columns: 1fr auto; gap: 20px; background: var(--card); padding: 25px; border-radius: 15px; border: 1px solid var(--panel); margin-bottom: 20px; align-items: center; }
            .controls { display: flex; gap: 10px; }
            .input-date { background: var(--panel); color: white; border: 1px solid #334155; padding: 8px; border-radius: 6px; }
            .btn { background: var(--accent); color: white; border: none; padding: 10px 20px; border-radius: 8px; font-weight: bold; cursor: pointer; transition: 0.2s; }
            .btn:active { transform: scale(0.95); }
            .progress-container { width: 100%; background: #1e293b; height: 35px; border-radius: 8px; margin: 20px 0; overflow: hidden; position: relative; border: 1px solid #334155; }
            .progress-bar { height: 100%; background: linear-gradient(90deg, #6366f1, #22c55e); width: 0%; transition: 0.5s; }
            .progress-text { position: absolute; width: 100%; text-align: center; line-height: 35px; font-weight: bold; font-size: 0.85rem; color: white; text-shadow: 1px 1px 2px black; }
            .main-grid { display: grid; grid-template-columns: 1fr 320px; gap: 20px; }
            .card { background: var(--card); padding: 20px; border-radius: 12px; border: 1px solid var(--panel); }
            table { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
            th { text-align: left; color: #64748b; padding: 10px; border-bottom: 2px solid var(--panel); }
            td { padding: 10px; border-bottom: 1px solid var(--panel); }
            .profit { color: var(--success); } .loss { color: var(--danger); }
            .ia-monitor { background: #000; padding: 15px; border-radius: 10px; border: 1px solid var(--accent); margin-bottom: 20px; text-align: center; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div>
                    <h1 style="margin:0;">🎯 CENTRAL DE <span style="color:var(--accent);">SIMULAÇÃO IA</span></h1>
                    <p style="color:#64748b; margin:5px 0 0 0;">Motor de Execução v3.5 (Análise Histórica Realista)</p>
                </div>
                <div class="controls">
                    <input type="date" id="data_inicio" class="input-date" value="{{ inicio }}">
                    <input type="date" id="data_fim" class="input-date" value="{{ fim }}">
                    <button class="btn" onclick="iniciar(false)">SIMULAR</button>
                    <button class="btn" style="background:#334155;" onclick="iniciar(true)">ALEATÓRIO</button>
                </div>
            </div>

            <div class="ia-monitor">
                <div style="font-size:0.7rem; color:#64748b; text-transform:uppercase;">Status da Inteligência Artificial</div>
                <div style="display:flex; justify-content:center; gap:40px; margin-top:10px;">
                    <div><span style="color:#94a3b8;">DATA:</span> <b id="iaDate">---</b></div>
                    <div><span style="color:#94a3b8;">CONFIANÇA:</span> <b id="iaProb" style="color:var(--accent); font-size:1.4rem;">0%</b></div>
                    <div><span style="color:#94a3b8;">ESTADO:</span> <b id="iaStatus">IDLE</b></div>
                </div>
            </div>

            <div class="progress-container">
                <div id="barra" class="progress-bar"></div>
                <div id="progresso_texto" class="progress-text">AGUARDANDO...</div>
            </div>

            <div class="main-grid">
                <div class="card">
                    <canvas id="equityChart" height="120"></canvas>
                    <div style="margin-top:20px; max-height:400px; overflow-y:auto;">
                        <table id="tradeTable">
                            <thead><tr><th>DATA/HORA</th><th>TIPO</th><th>PROB</th><th>PONTOS</th><th>RESULTADO</th></tr></thead>
                            <tbody id="tableBody"></tbody>
                        </table>
                    </div>
                </div>
                <div class="sidebar">
                    <div class="card">
                        <h3>📊 PERFORMANCE</h3>
                        <div style="font-size:0.8rem; color:#94a3b8;">Saldo Final:</div>
                        <div id="finalPnl" style="font-size:2rem; font-weight:bold;">R$ 0.00</div>
                        <hr style="border:0; border-top:1px solid #1e293b; margin:15px 0;">
                        <div style="display:flex; justify-content:space-between;"><span>Trades:</span><b id="totalTrades">0</b></div>
                        <div style="display:flex; justify-content:space-between; margin-top:10px;"><span>Win Rate:</span><b id="winRate" class="profit">0%</b></div>
                    </div>
                    <button class="btn" style="width:100%; margin-top:20px; background:var(--panel);" onclick="location.reload()">REINICIAR TUDO</button>
                </div>
            </div>
        </div>

        <script>
            let chart;
            function initChart() {
                chart = new Chart(document.getElementById('equityChart'), {
                    type: 'line',
                    data: { labels: [], datasets: [{ label: 'Equity', data: [1000], borderColor: '#8b5cf6', fill: true, backgroundColor: 'rgba(139, 92, 246, 0.05)', tension: 0.4, pointRadius: 0 }] },
                    options: { responsive: true, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { grid: { color: '#1e293b' } } } }
                });
            }

            function iniciar(aleatorio) {
                const ini = document.getElementById('data_inicio').value;
                const fim = document.getElementById('data_fim').value;
                fetch(`/start_backtest?inicio=${ini}&fim=${fim}&aleatorio=${aleatorio}`);
                atualizar();
            }

            function atualizar() {
                fetch('/get_results').then(r => r.json()).then(data => {
                    document.getElementById('barra').style.width = data.progress + '%';
                    document.getElementById('progresso_texto').innerText = data.progress + '% PROCESSADO';
                    document.getElementById('iaDate').innerText = data.current_date;
                    document.getElementById('iaProb').innerText = data.current_prob + '%';
                    document.getElementById('iaStatus').innerText = data.current_prob > 62 ? 'SINAL DETECTADO' : 'VARRENDO...';

                    if(data.results.length > 0) {
                        let html = ''; let wins = 0;
                        data.results.forEach(t => {
                            if(t.resultado > 0) wins++;
                            html += `<tr><td>${t.data}</td><td><b>${t.tipo}</b></td><td>${t.prob}</td><td>${t.pnl}</td><td class="${t.resultado > 0 ? 'profit' : 'loss'}">R$ ${t.resultado}</td></tr>`;
                        });
                        document.getElementById('tableBody').innerHTML = html;
                        document.getElementById('totalTrades').innerText = data.results.length;
                        const pnl = data.results[data.results.length-1].saldo_momento - (data.initial_balance || 1000);
                        document.getElementById('finalPnl').innerText = 'R$ ' + pnl.toFixed(2);
                        document.getElementById('finalPnl').className = pnl >= 0 ? 'profit' : 'loss';
                        document.getElementById('winRate').innerText = ((wins/data.results.length)*100).toFixed(1) + '%';

                        chart.data.labels = data.equity.map((_, i) => i);
                        chart.data.datasets[0].data = data.equity;
                        chart.update('none');
                    }
                    if(data.progress < 100) setTimeout(atualizar, 500);
                });
            }
            initChart();
        </script>
    </body>
    </html>
    """
    return render_template_string(template, inicio=data_inicio, fim=data_fim)

@app.route("/start_backtest")
def start_backtest():
    inicio = request.args.get("inicio")
    fim = request.args.get("fim")
    aleatorio = request.args.get("aleatorio") == "true"
    import threading
    threading.Thread(target=backtest_singleton.executar_simulacao, args=("WIN", inicio, fim, aleatorio)).start()
    return jsonify({"status": "ok"})

@app.route("/get_results")
def get_results():
    return jsonify({
        "progress": backtest_singleton.progress,
        "results": backtest_singleton.results,
        "equity": backtest_singleton.equity_curve,
        "initial_balance": backtest_singleton.initial_balance,
        "current_prob": backtest_singleton.current_prob,
        "current_date": backtest_singleton.current_date
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=False, use_reloader=False)

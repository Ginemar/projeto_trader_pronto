import sys
import os
import traceback
import threading
import warnings

# 1. Trava de Single-Thread para Bibliotecas de IA (Evita janelas abrindo no .exe)
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['VECLIB_MAXIMUM_THREADS'] = '1'
os.environ['NUMEXPR_NUM_THREADS'] = '1'

# 2. Silenciamento Total de Avisos
warnings.filterwarnings("ignore")

from core import dashboard_v2
from core import dashboard_backtest

def safe_run():
    """Executa o robô capturando erros de importação e execução"""
    # Se houver argumento --dashboard, desvia a execução ANTES do lock do robô
    if len(sys.argv) > 1 and sys.argv[1] == "--dashboard":
        import webbrowser
        from threading import Timer
        import logging
        log = logging.getLogger('werkzeug')
        log.setLevel(logging.ERROR)
        print("Iniciando Servidor do Dashboard...")
        Timer(2, lambda: webbrowser.open("http://127.0.0.1:5001")).start()
        dashboard_v2.app.run(host="0.0.0.0", port=5001, debug=False, use_reloader=False)
        return

    # 0. Proteção contra múltiplas instâncias do Robô (Singleton)
    import socket
    try:
        # Mudamos para 5003 para liberar 5002 para o Backtest
        global _lock_socket
        _lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _lock_socket.bind(('127.0.0.1', 5003))
    except socket.error:
        print("\n[AVISO] O Trader IA já está em execução!")
        print("Feche a outra instância antes de iniciar uma nova.")
        return

    try:
        print("--- INICIALIZANDO TRADER IA HUNTER ---")

        if not os.path.exists("configuracoes.json"):
            print(f"\n[ERRO] Arquivo 'configuracoes.json' não encontrado na pasta do .exe!")
            return

        print("Carregando motores de decisão...")
        import time
        from core.database import Database
        from core.cerebro import Cerebro

        try:
            db = Database()
            db.fechar()
            print("Banco de dados verificado.")
        except Exception as e:
            print(f"Aviso DB: {e}")

        # --- INICIALIZAR DASHBOARDS ---
        print("Subindo Interfaces Visuais...")
        def run_live():
            import logging
            logging.getLogger('werkzeug').setLevel(logging.ERROR)
            dashboard_v2.app.run(host="0.0.0.0", port=5001, debug=False, use_reloader=False)

        def run_backtest():
            import logging
            logging.getLogger('werkzeug').setLevel(logging.ERROR)
            dashboard_backtest.app.run(host="0.0.0.0", port=5002, debug=False, use_reloader=False)

        threading.Thread(target=run_live, daemon=True).start()
        threading.Thread(target=run_backtest, daemon=True).start()

        import webbrowser
        from threading import Timer
        print(f"\n>>> LIVE DASHBOARD: http://127.0.0.1:5001")
        print(f">>> CENTRAL BACKTEST: http://127.0.0.1:5002\n")

        Timer(4, lambda: webbrowser.open("http://127.0.0.1:5001")).start()
        Timer(6, lambda: webbrowser.open("http://127.0.0.1:5002")).start()

        print("Iniciando Cerebro e MT5...")
        cerebro = Cerebro()
        cerebro.executar()

    except Exception:
        print("\n" + "!"*60)
        print("FALHA CRÍTICA NO SISTEMA:")
        traceback.print_exc()
        print("!"*60)

def main():
    import multiprocessing
    multiprocessing.freeze_support()
    safe_run()

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
    print("\nO programa foi encerrado.")
    input("Pressione ENTER para fechar esta janela...")

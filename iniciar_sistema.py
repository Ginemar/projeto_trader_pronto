import threading
import time
import sys
import os
import webbrowser

print(">>> SISTEMA TRADER IA: CARREGANDO DEPENDENCIAS...")

from main import main

def iniciar():
    # O novo sistema (main.py) já gerencia a abertura do Dashboard v2 (Porta 5001)
    # e a inicialização de todos os módulos.
    
    print(">>> INICIANDO TRADER IA HUNTER PRO...")
    
    try:
        # Chama a função principal do robô
        main()
    except Exception as e:
        print(f"\n❌ ERRO CRÍTICO NO ROBÔ: {e}")
        import traceback
        traceback.print_exc()
        input("\nPressione ENTER para fechar...")

if __name__ == "__main__":
    # Suporte para executável PyInstaller
    if sys.platform.startswith('win'):
        import multiprocessing
        multiprocessing.freeze_support()

    try:
        iniciar()
    except Exception as e:
        print(f"\n❌ ERRO NA INICIALIZAÇÃO DO SISTEMA: {e}")
        import traceback
        traceback.print_exc()
        input("\nPressione ENTER para fechar...")

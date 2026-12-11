import subprocess
import os
import sys

def build():
    print("Iniciando processo de criação do executável (Correção XGBoost)...")

    # Nome do executável final (Alterado para evitar erro de permissão)
    exe_name = "TraderIA_Final"

    # Comando do PyInstaller com coleta total das bibliotecas de IA
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onefile",
        "--console",
        f"--name={exe_name}",
        "--add-data=machine_learning/*.joblib;machine_learning",
        "--add-data=core/*.py;core",
        "--add-data=agentes/*.py;agentes",
        "--add-data=meta_ia/*.py;meta_ia",
        # COLETAR TUDO DAS BIBLIOTECAS DE IA
        "--collect-all", "xgboost",
        "--collect-all", "lightgbm",
        "--collect-all", "sklearn",
        "--collect-all", "joblib",
        "--collect-all", "keras",
        "--hidden-import=xgboost",
        "--hidden-import=lightgbm",
        "--hidden-import=sklearn",
        "--hidden-import=sklearn.utils._cython_blas",
        "--hidden-import=core",
        "--hidden-import=core.dashboard_v2",
        "--hidden-import=core.cerebro",
        "--hidden-import=agentes",
        "--hidden-import=agentes.agente_sentinela",
        "--hidden-import=agentes.agente_catalisador",
        "--hidden-import=agentes.agente_tape_reading",
        "--hidden-import=agentes.agente_ia",
        "--hidden-import=agentes.agente_mercado",
        "--hidden-import=agentes.agente_contexto",
        "--hidden-import=agentes.agente_supervisor",
        "--hidden-import=agentes.coordenador",
        "--hidden-import=agentes.agente_correlacao_ibov",
        "--hidden-import=flask",
        "--hidden-import=pandas",
        "--hidden-import=numpy",
        "main.py"
    ]

    try:
        subprocess.check_call(cmd)

        # Automação: Copiar arquivos necessários para a pasta 'dist'
        import shutil
        arquivos_para_copiar = ["configuracoes.json", "firebase_key.json"]

        # Garantir que a pasta machine_learning existe no dist
        dist_ml_folder = os.path.join("dist", "machine_learning")
        if not os.path.exists(dist_ml_folder):
            os.makedirs(dist_ml_folder)

        print("\nCopiando arquivos de configuração e modelos para a pasta 'dist'...")
        for arq in arquivos_para_copiar:
            if os.path.exists(arq):
                shutil.copy(arq, os.path.join("dist", arq))
                print(f" - {arq} copiado com sucesso.")
            else:
                print(f" - [AVISO] {arq} não encontrado na raiz, não pôde ser copiado.")

        # Copiar modelos .joblib se existirem
        import glob
        modelos = glob.glob("machine_learning/*.joblib")
        for model_path in modelos:
            shutil.copy(model_path, dist_ml_folder)
            print(f" - Modelo {os.path.basename(model_path)} copiado para dist/machine_learning/")

        print("\n" + "="*50)
        print(f"SUCESSO! Executável reconstruído na pasta 'dist'.")
        print(f"Arquivo: dist/{exe_name}.exe")
        print("Os arquivos de configuração foram copiados automaticamente.")
        print("="*50)
    except subprocess.CalledProcessError as e:
        print(f"Erro ao gerar executável: {e}")

if __name__ == "__main__":
    build()

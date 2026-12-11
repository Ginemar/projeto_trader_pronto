import subprocess
import os
import shutil
import glob

def build_prop():
    print("🚀 Gerando versão TRADER IA - MODO MESA PROPRIETÁRIA...")

    # 1. Backup do config original
    if os.path.exists("configuracoes.json"):
        shutil.copy("configuracoes.json", "configuracoes_bak.json")

    # 2. Usa o config da mesa
    if os.path.exists("configuracoes_prop.json"):
        shutil.copy("configuracoes_prop.json", "configuracoes.json")
    else:
        print("Erro: configuracoes_prop.json não encontrado!")
        return

    exe_name = "TraderIA_PropFirm_Edition"

    cmd = [
        "pyinstaller", "--noconfirm", "--onefile", "--console",
        f"--name={exe_name}",
        "--add-data=machine_learning/*.joblib;machine_learning",
        "--collect-all", "xgboost", "--collect-all", "lightgbm",
        "--collect-all", "sklearn", "--collect-all", "joblib",
        "--hidden-import=agentes.agente_catalisador",
        "--hidden-import=core.cerebro",
        "main.py"
    ]

    try:
        subprocess.check_call(cmd)

        # Copia os arquivos para dist
        dist_ml_folder = os.path.join("dist", "machine_learning")
        if not os.path.exists(dist_ml_folder): os.makedirs(dist_ml_folder)

        shutil.copy("configuracoes.json", os.path.join("dist", "configuracoes.json"))
        if os.path.exists("firebase_key.json"):
            shutil.copy("firebase_key.json", os.path.join("dist", "firebase_key.json"))

        for model_path in glob.glob("machine_learning/*.joblib"):
            shutil.copy(model_path, dist_ml_folder)

        print(f"\n✅ SUCESSO! Versão MESA PROPRIETÁRIA gerada: dist/{exe_name}.exe")

    finally:
        # 3. Restaura o config original
        if os.path.exists("configuracoes_bak.json"):
            shutil.move("configuracoes_bak.json", "configuracoes.json")

if __name__ == "__main__":
    build_prop()

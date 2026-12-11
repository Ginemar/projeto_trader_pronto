import subprocess
import os
import sys
import shutil
import glob

def build():
    print("🚀 Iniciando Compilação do TraderIA Pro V3 (Nova Arquitetura)...")

    # Nome do executável final
    exe_name = "TraderIA_Pro_V3"

    # Caminho base do projeto
    project_root = os.path.dirname(os.path.abspath(__file__))
    src_path = os.path.join(project_root, "trading_bot", "src")
    entry_point = os.path.join(src_path, "presentation", "main.py")

    # Comando do PyInstaller
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onefile",
        "--console",
        f"--name={exe_name}",
        f"--paths={src_path}",
        # Inclusão de pastas de dados
        f"--add-data={os.path.join(project_root, 'machine_learning')}/*.joblib;machine_learning",
        # Coleta de dependências pesadas
        "--collect-all", "xgboost",
        "--collect-all", "lightgbm",
        "--collect-all", "sklearn",
        "--collect-all", "joblib",
        # Imports implícitos da nova estrutura
        "--hidden-import=infrastructure",
        "--hidden-import=infrastructure.adapters",
        "--hidden-import=infrastructure.adapters.mt5_broker",
        "--hidden-import=infrastructure.adapters.sqlite_repository",
        "--hidden-import=infrastructure.adapters.sqlite_knowledge_base",
        "--hidden-import=infrastructure.ml",
        "--hidden-import=infrastructure.ml.ensemble_model",
        "--hidden-import=infrastructure.ml.regime_model",
        "--hidden-import=application",
        "--hidden-import=application.services",
        "--hidden-import=application.services.analysis",
        "--hidden-import=application.services.analysis.market_regime_service",
        "--hidden-import=application.services.analysis.liquidity_service",
        "--hidden-import=application.services.analysis.feature_service",
        "--hidden-import=application.services.trading_engine",
        "--hidden-import=application.services.decision_service",
        "--hidden-import=application.services.position_manager",
        "--hidden-import=application.services.risk_management_service",
        "--hidden-import=application.services.sentinel_agent",
        "--hidden-import=application.services.catalyst_agent",
        "--hidden-import=domain",
        "--hidden-import=domain.entities",
        "--hidden-import=domain.interfaces",
        "--hidden-import=pandas",
        "--hidden-import=numpy",
        "--hidden-import=MetaTrader5",
        entry_point
    ]

    try:
        subprocess.check_call(cmd)

        # Automação pós-build: Preparar pasta 'dist'
        print("\n📦 Finalizando pacote na pasta 'dist'...")

        # Copiar configurações
        shutil.copy("configuracoes.json", os.path.join("dist", "configuracoes.json"))

        # Criar pasta de modelos no dist para referência externa se necessário
        dist_ml_folder = os.path.join("dist", "machine_learning")
        if not os.path.exists(dist_ml_folder):
            os.makedirs(dist_ml_folder)

        modelos = glob.glob("machine_learning/*.joblib")
        for model_path in modelos:
            shutil.copy(model_path, dist_ml_folder)

        print("\n" + "="*50)
        print(f"✅ SUCESSO! Executável gerado: dist/{exe_name}.exe")
        print("A arquitetura limpa foi compilada com todas as dependências de IA.")
        print("="*50)

    except Exception as e:
        print(f"❌ Erro durante a compilação: {e}")

if __name__ == "__main__":
    build()

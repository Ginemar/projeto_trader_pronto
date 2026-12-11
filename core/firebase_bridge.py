import time
import json
import os
import sqlite3
import threading
from datetime import datetime
try:
    import firebase_admin
    from firebase_admin import credentials, firestore
except ImportError:
    firebase_admin = None

class FirebaseBridge:
    def __init__(self, credenciais_path="firebase_key.json"):
        # Determina o caminho base
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.getcwd()

        self.db_path = os.path.join(base_dir, "trader_ia.db")
        self.config_path = os.path.join(base_dir, "configuracoes.json")
        self.estado_path = os.path.join(base_dir, "estado.json")
        self.credenciais_path = os.path.join(base_dir, credenciais_path)

        self.fs_db = None
        self.rodando = False

        if firebase_admin and os.path.exists(self.credenciais_path):
            try:
                cred = credentials.Certificate(self.credenciais_path)
                firebase_admin.initialize_app(cred)
                self.fs_db = firestore.client()
                print("[FIREBASE] Conectado com sucesso.")
            except Exception as e:
                print(f"[FIREBASE] Erro ao conectar: {e}")
        else:
            print(f"[FIREBASE] SDK não instalado ou chave {self.credenciais_path} não encontrada.")

    def sincronizar_dados(self):
        """Lê os dados locais e envia para o Firestore"""
        while self.rodando:
            if self.fs_db:
                try:
                    # 1. Sincronizar Estado Atual
                    if os.path.exists(self.estado_path):
                        try:
                            with open(self.estado_path, 'r', encoding='utf-8') as f:
                                conteudo = f.read()
                                if conteudo.strip():
                                    estado = json.loads(conteudo)
                                    self.fs_db.collection("bot_status").document("atual").set(estado)
                        except (json.JSONDecodeError, ValueError):
                            pass # Arquivo pode estar sendo escrito no momento

                    # 2. Sincronizar Últimas Operações (SQLite -> Firestore)
                    if os.path.exists(self.db_path):
                        conn = sqlite3.connect(self.db_path)
                        cursor = conn.cursor()
                        try:
                            cursor.execute("SELECT * FROM operacoes ORDER BY id DESC LIMIT 10")
                            colunas = [description[0] for description in cursor.description]
                            rows = cursor.fetchall()

                            trades = []
                            for row in rows:
                                trades.append(dict(zip(colunas, row)))

                            self.fs_db.collection("bot_history").document("ultimos_trades").set({"data": trades})
                        except sqlite3.OperationalError as e:
                            if "no such table" in str(e):
                                pass # Tabela ainda não criada pelo Cerebro
                            else:
                                raise e
                        finally:
                            conn.close()

                except Exception as e:
                    print(f"[FIREBASE] Erro na sincronização: {e}")

            time.sleep(10) # Sincroniza a cada 10 segundos

    def escutar_comandos(self):
        """Escuta mudanças no Firestore para controlar o robô"""
        if not self.fs_db: return

        def on_snapshot(doc_snapshot, changes, read_time):
            for doc in doc_snapshot:
                comando = doc.to_dict()
                if comando:
                    self.aplicar_comando_local(comando)

        doc_ref = self.fs_db.collection("bot_control").document("comandos")
        doc_ref.on_snapshot(on_snapshot)

    def aplicar_comando_local(self, comando):
        """Altera o configuracoes.json baseado no app"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config = json.load(f)

                # Exemplo: mudar ativos_disponiveis via app
                alterou = False
                if "ativos" in comando:
                    config["ativos_disponiveis"] = comando["ativos"]
                    alterou = True

                if alterou:
                    with open(self.config_path, 'w') as f:
                        json.dump(config, f, indent=4)
                    print("[FIREBASE] Configurações atualizadas via App remoto.")
        except Exception as e:
            print(f"[FIREBASE] Erro ao aplicar comando: {e}")

    def iniciar(self):
        self.rodando = True
        threading.Thread(target=self.sincronizar_dados, daemon=True).start()
        threading.Thread(target=self.escutar_comandos, daemon=True).start()

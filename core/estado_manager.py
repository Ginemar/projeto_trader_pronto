import json
import os
import sys

class EstadoManager:

    @staticmethod
    def obter_caminho():
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_path, "estado.json")

    @staticmethod
    def salvar(estado):
        with open(
            EstadoManager.obter_caminho(),
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(estado, f, indent=4)

    @staticmethod
    def carregar():
        caminho = EstadoManager.obter_caminho()
        try:
            if os.path.exists(caminho):
                with open(caminho, "r", encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass

        return {
            "status": "OFFLINE",
            "preco": 0,
            "regime": "NEUTRO",
            "ativo": "AGUARDANDO",
            "ultima_atualizacao": "",
            "mensagens_ia": []
        }

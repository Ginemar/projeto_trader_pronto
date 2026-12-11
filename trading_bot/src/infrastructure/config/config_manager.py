import json
import os

class ConfigManager:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = self.load_config()

    def load_config(self):
        if not os.path.exists(self.config_path): return {}
        with open(self.config_path, 'r', encoding='utf-8') as f: return json.load(f)

    def get(self, key, default=None):
        keys = key.split('.'); value = self.config
        for k in keys:
            if isinstance(value, dict): value = value.get(k, default)
            else: return default
        return value

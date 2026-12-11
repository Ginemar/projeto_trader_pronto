from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib
import os
import sys
import pandas as pd
import numpy as np
import warnings

# Silencia avisos técnicos de processamento paralelo e outros UserWarnings
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# Tentativa de importação de modelos avançados (opcionais para não quebrar o código)
try:
    from xgboost import XGBClassifier
    import lightgbm as lgb
    HAS_ADVANCED = True
except Exception as e:
    HAS_ADVANCED = False
    print(f"⚠️ Aviso: Bibliotecas de IA avançadas (XGB/LGB) não carregadas: {e}")

def obter_raiz_projeto():
    if getattr(sys, 'frozen', False):
        # Se for executável, tenta primeiro a pasta do executável, depois a pasta temporária do PyInstaller
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Removida a importação global para evitar Importação Circular
# from core.self_correction import SelfCorrection

class TradingIA:
    """
    IA DEFINITIVA - ENSEMBLE DE MODELOS
    Combina MLP, RandomForest, XGBoost e LightGBM para uma decisão ultra robusta.
    """
    def __init__(self):
        raiz = obter_raiz_projeto()
        ml_folder = os.path.join(raiz, "machine_learning")
        if not os.path.exists(ml_folder):
            os.makedirs(ml_folder)

        # Caminhos dos Modelos
        self.paths = {
            "mlp": os.path.join(ml_folder, "modelo_mlp.joblib"),
            "rf": os.path.join(ml_folder, "modelo_rf.joblib"),
            "xgb": os.path.join(ml_folder, "modelo_xgb.joblib"),
            "lgb": os.path.join(ml_folder, "modelo_lgb.joblib"),
            "scaler": os.path.join(ml_folder, "scaler_ensemble.joblib")
        }

        self.models = {}
        loaded_count = 0
        for name, path in self.paths.items():
            if name != "scaler":
                # Se for um modelo avançado e a biblioteca não estiver disponível, pula
                if name in ["xgb", "lgb"] and not HAS_ADVANCED:
                    continue

                model = self._carregar(path)
                # Força Single Core se estiver no executável para evitar bugs de Multiprocessing
                if model and getattr(sys, 'frozen', False):
                    if hasattr(model, 'n_jobs'):
                        model.n_jobs = 1

                if model:
                    self.models[name] = model
                    loaded_count += 1
                else:
                    # Só avisa se o modelo for esperado (MLP/RF sempre, XGB/LGB apenas se HAS_ADVANCED)
                    if name in ["mlp", "rf"] or (name in ["xgb", "lgb"] and HAS_ADVANCED):
                        print(f"⚠️ Aviso: Modelo {name} não encontrado em {path}")

        self.scaler = self._carregar(self.paths["scaler"])
        if self.scaler:
            print(f"[OK] IA Ensemble: {loaded_count} modelos carregados com sucesso.")
        else:
            print("[ERRO] ERRO CRÍTICO: Scaler da IA não encontrado. A IA não funcionará corretamente.")

    def _carregar(self, caminho):
        if os.path.exists(caminho):
            try: return joblib.load(caminho)
            except: return None
        return None

    def preparar_features(self, df):
        if len(df) < 100: return None

        # Importação local para evitar importação circular
        try:
            from core.self_correction import SelfCorrection
            perf_score = SelfCorrection.obter_ajuste_performance()
        except:
            perf_score = 1.0

        f = pd.DataFrame()
        # Preço e Retorno
        f['ret'] = df['close'].pct_change()
        f['vol_std'] = f['ret'].rolling(20).std()
        f['vol_z'] = (f['vol_std'] - f['vol_std'].rolling(50).mean()) / f['vol_std'].rolling(50).std()

        # Momento e Osciladores
        f['rsi'] = self._rsi(df['close'])
        f['hurst'] = self._calcular_hurst(df['close'])

        # Volume e Fluxo
        f['v_norm'] = df['tick_volume'] / df['tick_volume'].rolling(50).mean()

        # Médias e Tendência
        f['ema_diff'] = (df['close'].ewm(9).mean() - df['close'].ewm(21).mean()) / df['close']
        f['chaos'] = f['vol_std'].rolling(10).std()

        sma20 = df['close'].rolling(20).mean()
        std20 = df['close'].rolling(20).std()
        f['bb_width'] = (std20 * 4) / sma20

        # Contexto e Performance
        f['perf_score'] = perf_score
        f['range'] = (df['high'] - df['low']) / df['close']

        # --- NOVO: FEATURES INSTITUCIONAIS ---
        # 1. Detecção de Fair Value Gap (FVG)
        f['fvg_up'] = np.where((df['low'].shift(-2) > df['high']), 1, 0)
        f['fvg_down'] = np.where((df['high'].shift(-2) < df['low']), 1, 0)

        # 2. Força do Candles (Marubozu/Rejeição)
        f['body_pct'] = abs(df['close'] - df['open']) / (df['high'] - df['low'] + 1e-6)

        # 3. Tendência de Volume
        f['vol_ema'] = df['tick_volume'] / df['tick_volume'].ewm(span=20).mean()

        return f.dropna()

    def _calcular_hurst(self, series, window=30):
        try:
            lags = range(2, window // 2)
            tau = []
            for lag in lags:
                diffs = series[lag:].values - series[:-lag].values
                std = np.std(diffs)
                tau.append(std if std > 0 else 1e-6)
            poly = np.polyfit(np.log(lags), np.log(tau), 1)
            return poly[0] * 2.0
        except: return 0.5

    def _rsi(self, s, p=14):
        d = s.diff()
        g = (d.where(d > 0, 0)).rolling(p).mean()
        l = (-d.where(d < 0, 0)).rolling(p).mean()
        return 100 - (100 / (1 + g/l))

    def treinar(self, df):
        """Treina o Ensemble de modelos com OTIMIZAÇÃO DE MEMÓRIA E CPU"""
        X_raw = self.preparar_features(df).astype(np.float32)
        y = df.loc[X_raw.index, 'target']

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X_raw)

        # Determina o número de jobs: -1 (todos os núcleos) em script, 1 (segurança) em .exe
        n_cores = 1 if getattr(sys, 'frozen', False) else -1

        # 1. MLP (Rede Neural)
        self.models["mlp"] = MLPClassifier(
            hidden_layer_sizes=(100, 50),
            max_iter=500,
            early_stopping=True,
            n_iter_no_change=10,
            random_state=42
        )
        self.models["mlp"].fit(X_scaled, y)

        # 2. Random Forest
        self.models["rf"] = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            n_jobs=n_cores,
            random_state=42
        )
        self.models["rf"].fit(X_scaled, y)

        # 3. XGBoost e LightGBM
        if HAS_ADVANCED:
            self.models["xgb"] = XGBClassifier(
                n_estimators=100,
                learning_rate=0.05,
                max_depth=6,
                n_jobs=n_cores,
                tree_method='hist',
                random_state=42
            )
            self.models["xgb"].fit(X_scaled, y)

            self.models["lgb"] = lgb.LGBMClassifier(
                n_estimators=100,
                learning_rate=0.05,
                num_leaves=31,
                n_jobs=n_cores,
                importance_type='gain',
                random_state=42
            )
            self.models["lgb"].fit(X_scaled, y)

        # Salva tudo
        for name, model in self.models.items():
            if model: joblib.dump(model, self.paths[name])
        joblib.dump(self.scaler, self.paths["scaler"])
        print("Ensemble de modelos treinado e salvo com sucesso.")

    def predizer_lote(self, df):
        """Predição em lote (Batch) para Backtests e Validação rápida"""
        if not self.models.get("mlp") or self.scaler is None:
            return pd.Series([0] * len(df))

        X_raw = self.preparar_features(df).astype(np.float32)
        if X_raw.empty: return pd.Series()

        # Alinhamento
        if hasattr(self.scaler, "feature_names_in_"):
            X_raw = X_raw[self.scaler.feature_names_in_]

        X_scaled = self.scaler.transform(X_raw)

        # Média das Probabilidades de todos os modelos
        all_probs = []
        for name, model in self.models.items():
            if model:
                all_probs.append(model.predict_proba(X_scaled))

        avg_probs = np.mean(all_probs, axis=0)
        # Retorna classe com maior probabilidade e a prob em si
        votos = np.argmax(avg_probs, axis=1)
        probs = np.max(avg_probs[:, 1:], axis=1) * 100

        return pd.DataFrame({
            "voto": votos,
            "prob": probs,
            "neutro_prob": avg_probs[:, 0] * 100
        }, index=X_raw.index)

    def predizer(self, df):
        """Votação Final do Ensemble com Robustez de Features"""
        if not self.models.get("mlp") or self.scaler is None:
            return {"prob": 50, "threshold": 0.55}

        X_raw = self.preparar_features(df)
        if X_raw is None or X_raw.empty: return {"prob": 50, "threshold": 0.55}

        try:
            X_last = X_raw.tail(1)

            # --- FIX: Alinhamento de Features para evitar erro de nomes não vistos ---
            # Se o scaler tiver nomes de features gravados, filtramos para bater
            if hasattr(self.scaler, "feature_names_in_"):
                X_last = X_last[self.scaler.feature_names_in_]
            elif hasattr(self.models["mlp"], "feature_names_in_"):
                X_last = X_last[self.models["mlp"].feature_names_in_]

            X_scaled = self.scaler.transform(X_last)

            votos = []
            probs_lista = []

            for name, model in self.models.items():
                if model:
                    pred = model.predict(X_scaled)[0]
                    votos.append(pred)
                    probs_lista.append(model.predict_proba(X_scaled)[0])

            # Votação Majoritária (Classe 0: Neutro, 1: Compra, 2: Venda)
            voto_final = max(set(votos), key=votos.count)

            # Média das Probabilidades
            probs_avg = np.mean(probs_lista, axis=0)
            prob_ruido = probs_avg[0]
            prob_compra = probs_avg[1]
            prob_venda = probs_avg[2]

            prob_final = max(prob_compra, prob_venda) * 100

            # --- REGRA DE CONVICÇÃO (SEM CHUTES) ---
            # Só votamos se a probabilidade for maior que o ruído e tivermos um mínimo de convicção
            if voto_final == 0:
                if prob_compra > prob_venda and prob_compra > 0.40:
                    voto_final = 1
                elif prob_venda > prob_compra and prob_venda > 0.40:
                    voto_final = 2
                else:
                    voto_final = 0

            # Debug Log para console
            if prob_final > 60:
                print(f"--- [DEBUG IA] Prob: {prob_final:.2f}% | Voto: {voto_final} | Ruído: {prob_ruido*100:.2f}% ---")

            # Ajuste de Threshold Dinâmico
            chaos = X_raw['chaos'].iloc[-1]
            avg_chaos = X_raw['chaos'].mean()
            # Filtro de Confiança Institucional (Destravado para 0.45)
            threshold = 0.45 # Reduzido de 0.50 para destravar o robô

            # Se houver conflito entre os modelos, aumentamos o threshold levemente
            consenso = votos.count(voto_final) / len(votos)
            if consenso < 0.6: threshold += 0.05

            if chaos > avg_chaos * 2.0: threshold += 0.05
            if prob_ruido > 0.7: threshold += 0.05

            # Detalhes de Saída (BE/Trailing)
            volatilidade = X_raw['vol_std'].iloc[-1]
            avg_vol = X_raw['vol_std'].mean()

            return {
                "prob": round(prob_final, 2),
                "threshold": round(threshold, 2),
                "voto_final": "COMPRA" if voto_final == 1 else ("VENDA" if voto_final == 2 else "NEUTRO"),
                "consenso": round(consenso * 100, 1),
                "prob_ruido": round(prob_ruido * 100, 2),
                "be_gatilho": 80 if volatilidade > avg_vol * 1.5 else 60,
                "be_offset": 15 if volatilidade > avg_vol * 1.5 else 10,
                "trail_inicio": 120 if volatilidade > avg_vol * 1.5 else 100,
                "trail_dist": 60 if volatilidade > avg_vol * 1.5 else 40
            }
        except Exception as e:
            print(f"Erro Ensemble: {e}")
            return {"prob": 50, "threshold": 0.60}

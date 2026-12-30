# 🌱 Irrigation intelligent — IA embarquée (Master IA, FSSM)

Mini-projet du module **IA embarquée** : système d'irrigation intelligent qui prédit le besoin d'arrosage à partir de capteurs de sol (The Things Network) et de données météo (Open-Meteo).

## Structure du projet

```
.
├── week1/                          # Exploration des données
│   ├── model_IA_embarque_final (1).ipynb
│   ├── projet_ia_embarqué.ipynb
│   ├── Mini-Projet.pdf             # énoncé du mini-projet
│   ├── Soil Data/                  # humidité du sol (xlsx)
│   └── weather Data/               # température (xlsx)
├── week2/                          # Pipeline ML et entraînement
│   ├── irrigation_pipeline_week2.ipynb
│   ├── week2.ipynb
│   ├── Soil Moisture.xlsx
│   ├── weather Data/               # Avril 2026 (les mois précédents sont dans week1)
│   └── outputs/                    # figures d'évaluation
└── week3/irrigation_app_week3/     # Application Flask finale
    ├── app.py                      # serveur + logique IA + boucle en arrière-plan
    ├── templates/index.html        # tableau de bord (HTML + Chart.js)
    ├── irrigation_model.pkl        # Random Forest entraîné
    ├── scaler.pkl
    ├── config.json                 # features, seuil, métriques
    ├── requirements.txt
    └── README.md                   # détail de l'application
```

## Ce que fait le projet

1. **Week 1** — analyse et nettoyage des données de sol et de météo.
2. **Week 2** — création des features (fenêtres glissantes, lags, encodage cyclique), entraînement d'un **Random Forest** (seuil 0,58 ; recall 0,90 ; precision 0,82 sur le test).
3. **Week 3** — application Flask qui interroge TTN et Open-Meteo toutes les 20 minutes, décide d'irriguer (ON/OFF), gère le contrôle manuel, les alertes, la journalisation et un tableau de bord en temps réel.

## Lancer l'application (week3)

```bash
cd week3/irrigation_app_week3
pip install -r requirements.txt
pip install scikit-learn joblib   # nécessaire pour charger le modèle .pkl
```

Définir les variables d'environnement (ne jamais mettre la clé dans le code) :

```bash
# Linux / macOS
export TTN_API_KEY="votre_cle_ttn"
export TTN_APP_ID="votre_app_id"

# Windows (PowerShell)
$env:TTN_API_KEY = "votre_cle_ttn"
$env:TTN_APP_ID  = "votre_app_id"
```

Puis :

```bash
python app.py
# ouvrir http://localhost:5000
```

Sans `TTN_API_KEY`, l'application fonctionne avec des données simulées.

## Sécurité

La clé API TTN n'est pas dans le dépôt. Elle est lue depuis la variable d'environnement `TTN_API_KEY` (voir `.env.example`).

## Auteurs

Projet réalisé dans le cadre du Master Intelligence Artificielle — FSSM.

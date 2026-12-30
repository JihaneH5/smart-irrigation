# Irrigation intelligent — IA embarquée

Mini-projet du module **IA embarquée** (Master Intelligence Artificielle, FSSM).
Le système estime le besoin d'arrosage à partir de mesures de sol (The Things Network) et de données météo (Open-Meteo), puis pilote une pompe d'irrigation via une interface web.

## Structure du dépôt

```
.
├── docs/
│   └── Mini-Projet.pdf              # énoncé du mini-projet
├── week1/                           # Semaine 1 : préparation des données et premier modèle
│   ├── model_cnn_bilstm.ipynb
│   └── data/
│       ├── soil/                    # humidité du sol (xlsx)
│       └── weather/                 # relevés météo décembre 2025 – mars 2026
├── week2/                           # Semaine 2 : pipeline ML et évaluation
│   ├── pipeline_irrigation.ipynb
│   ├── data/
│   │   ├── soil/
│   │   └── weather/                 # relevés avril 2026
│   └── outputs/                     # figures d'évaluation
├── app/                             # Semaine 3 : application Flask
│   ├── app.py
│   ├── templates/index.html
│   ├── irrigation_model.pkl         # Random Forest entraîné
│   ├── scaler.pkl
│   ├── config.json
│   ├── requirements.txt
│   └── README.md
├── .env.example
└── .gitignore
```

## Données

- **Sol** : mesures de `water_SOIL`, `temp_SOIL`, `conduct_SOIL`, tension de batterie, etc.
- **Météo** : température, humidité, pluie, vent, pression, rayonnement, UV.

Les fichiers sont fournis dans `week1/data` et `week2/data`.

## Démarche

### Semaine 1 — modèle séquentiel
Nettoyage des fichiers météo et de sol, mise en forme des séries temporelles, puis entraînement d'un modèle **CNN-BiLSTM avec mécanisme d'attention** pour la prédiction d'irrigation.

### Semaine 2 — pipeline complet
- Fusion des données sol et météo.
- Création des variables : encodage cyclique (heure, jour de l'année, jour de la semaine), fenêtres glissantes 3 h / 6 h / 12 h, lags.
- Entraînement d'un **Random Forest** (300 arbres, profondeur 12), seuil de décision 0,58.
- Évaluation sur le jeu de test : recall 0,90 ; précision 0,82.
- Sauvegarde du modèle, du scaler et de la configuration.

### Semaine 3 — application
Application Flask qui interroge TTN et Open-Meteo toutes les 20 minutes, applique le modèle (ou une règle simple si le modèle est absent), commande la pompe, gère les alertes et journalise les mesures. Détails dans [`app/README.md`](app/README.md).

## Lancer l'application

```bash
cd app
pip install -r requirements.txt
```

Définir la clé TTN (ne jamais la mettre dans le code) :

```bash
# Linux / macOS
export TTN_API_KEY="votre_cle_ttn"
export TTN_APP_ID="votre_app_id"

# Windows PowerShell
$env:TTN_API_KEY = "votre_cle_ttn"
$env:TTN_APP_ID  = "votre_app_id"
```

Puis démarrer le serveur :

```bash
python app.py
```

Ouvrir <http://localhost:5000>. Sans `TTN_API_KEY`, l'application utilise des valeurs simulées.

## Sécurité

La clé API TTN est lue depuis la variable d'environnement `TTN_API_KEY`. Le fichier `.env.example` donne les variables attendues ; le fichier `.env` est ignoré par Git.

## Auteurs

Projet réalisé par **Jihane Hamouchi** dans le cadre du Master Intelligence Artificielle — FSSM.

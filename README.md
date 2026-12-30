# Smart Irrigation — IA embarquée

Mini-projet du module **IA embarquée** (Master Intelligence Artificielle, FSSM).
Le système estime le besoin d'arrosage à partir de mesures de sol (The Things Network) et de données météo (Open-Meteo), puis pilote une pompe via une interface web.

## Structure du dépôt

```
.
├── docs/
│   └── Mini-Projet.pdf              # énoncé du mini-projet
├── week1/                           # Semaine 1 : préparation des données et modèle CNN-BiLSTM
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

- **Sol** : mesures de `water_SOIL`, `temp_SOIL`, `conduct_SOIL`, tension de batterie, etc., une mesure toutes les 20 minutes.
- **Météo** : température, humidité, pluie, vent, pression, rayonnement, UV (fichiers mensuels).
- Après nettoyage : **7 995 mesures** et **110 variables**, dont **91 irrigations** (1,14 % des lignes). La cible est donc fortement déséquilibrée, ce qui a guidé le choix des métriques (rappel et précision sur la classe « Irrigation », pas l'accuracy).

## Travail effectué

### Semaine 1 — modèle séquentiel CNN-BiLSTM

- Nettoyage des fichiers météo (en-têtes variables, dates) et du fichier de sol.
- Mise en forme des séries temporelles par pas de 20 minutes.
- Construction d'un modèle **CNN-BiLSTM avec mécanisme d'attention**, optimisé pour la précision avec un rappel minimal de 60 %.
- Évaluation sur le jeu de test et recherche du seuil de décision.

**Résultats (test)**

| Seuil | Rappel | Précision | Faux positifs |
|---|---|---|---|
| 0,50 (par défaut) | 1,00 | 0,13 | 166 |
| 0,32 (retenu) | 0,72 | 0,23 | 55 |

ROC-AUC : 0,97. Le modèle détecte bien les irrigations mais produit trop de fausses alertes (précision 23 %). De plus, un réseau récurrent est lourd à faire tourner sur un Raspberry Pi. Ces deux limites ont conduit à changer d'approche en semaine 2.

### Semaine 2 — pipeline complet et Random Forest

- Nettoyage du sol : filtre physique, suppression des valeurs aberrantes par écart interquartile.
- Fusion des données sol et météo sur l'horodatage.
- Création des variables :
  - temporelles cycliques (heure, jour de l'année, jour de la semaine, indicatrice jour/nuit, encodage du vent) ;
  - fenêtres glissantes 3 h, 6 h et 12 h (moyenne, écart-type) et différences ;
  - agrégats journaliers (J-1) et hebdomadaires (7 jours glissants).
- Découpage **chronologique strict** sans mélange : 5 596 lignes d'entraînement, 1 199 de validation, 1 200 de test (les plus récentes), pour éviter toute fuite de données.
- Entraînement d'un **Random Forest** (300 arbres, profondeur 12, classes équilibrées), seuil de décision fixé à **0,58**.
- Sauvegarde du modèle, du scaler et de la configuration, puis simulation de la boucle de décision temps réel.

**Résultats sur le jeu de test**

| Classe | Précision | Rappel | F1 | Effectif |
|---|---|---|---|---|
| Pas d'irrigation | 1,00 | 1,00 | 1,00 | 1 190 |
| Irrigation | 0,82 | 0,90 | 0,86 | 10 |

| Métrique | Valeur |
|---|---|
| Rappel (irrigation) | 0,90 |
| Précision (irrigation) | 0,82 |
| F1 | 0,86 |
| F0,8 | 0,85 |
| Accuracy | 1,00 |
| ROC-AUC | 0,9997 |

**Variables les plus importantes**

| Variable | Importance |
|---|---|
| `water_SOIL` | 0,153 |
| `water_SOIL_roll_std_3h` | 0,138 |
| `water_SOIL_diff3h` | 0,114 |
| `water_SOIL_roll_std_6h` | 0,108 |
| `water_SOIL_roll_std_12h` | 0,072 |
| `water_SOIL_roll_mean_3h` | 0,058 |

L'humidité du sol et sa dynamique récente (variation sur 3 h, écart-type) portent l'essentiel de la décision.

**Lecture des résultats** : le Random Forest est léger (environ 1 Mo, pas de GPU), interprétable et nettement plus précis que le modèle de la semaine 1 (précision 0,82 contre 0,23, rappel 0,90 contre 0,72). Il est donc retenu pour l'application. Réserve : le jeu de test ne contient que 10 irrigations, ce qui rend les métriques sensibles au moindre cas ; elles restent indicatives.

### Semaine 3 — application Flask

Application qui interroge TTN et Open-Meteo toutes les 20 minutes, applique le modèle (ou une règle simple si le modèle est absent), commande la pompe, gère les alertes et journalise les mesures. Détails dans [`app/README.md`](app/README.md).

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

Projet réalisé par **Jihane Hamouchi** et **Doaa Haji** dans le cadre du Master Intelligence Artificielle — FSSM.

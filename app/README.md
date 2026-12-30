# Application d'irrigation — Flask

Interface web de pilotage du système d'irrigation. Elle interroge la station météo Open-Meteo et l'application The Things Network (TTN), applique le modèle entraîné en semaine 2, puis commande la pompe.

## Contenu

```
app/
├── app.py                  # serveur Flask, logique de décision, boucle en arrière-plan
├── templates/index.html    # tableau de bord (HTML + Chart.js)
├── irrigation_model.pkl    # Random Forest (300 arbres, profondeur 12)
├── scaler.pkl              # RobustScaler ajusté sur les variables d'entrée
├── config.json             # liste des variables, seuil, métriques
├── requirements.txt
└── README.md
```

## Installation

```bash
pip install -r requirements.txt
```

Variables d'environnement :

| Variable | Rôle | Valeur par défaut |
|---|---|---|
| `TTN_API_KEY` | clé API The Things Network | aucune (données simulées) |
| `TTN_APP_ID` | identifiant de l'application TTN | `a8404180a75e149b` |

```bash
export TTN_API_KEY="votre_cle_ttn"   # Linux / macOS
$env:TTN_API_KEY = "votre_cle_ttn"    # Windows PowerShell
```

## Démarrage

```bash
python app.py
```

Ouvrir <http://localhost:5000>. Sur Raspberry Pi, l'interface est accessible depuis le réseau local : `http://<ip-du-raspberry>:5000`.

## Fonctionnement

- Une tâche de fond interroge TTN et Open-Meteo toutes les 20 minutes.
- La décision d'irrigation combine la logique apprise en semaine 2 (`ai_predict`) et un seuil d'humidité.
- Si le modèle n'est pas chargé, l'application applique une règle simple (`humidity < 15 %`).
- L'utilisateur peut prendre la main : le mode manuel est prioritaire sur la décision automatique.
- Un délai de 60 minutes entre deux arrosages évite les déclenchements répétés ; la pompe simulée tourne 30 minutes.

## Niveaux du tableau de bord

### Niveau 1 — affichage
- Humidité du sol en temps réel.
- Décision de l'IA (ON / OFF) et état de la pompe.
- Mise en page adaptée au PC et au mobile.

### Niveau 2 — contrôle manuel
- Boutons « Start Irrigation » et « Stop Irrigation ».
- Interrupteur « Enable Manual Override » : les ordres de l'utilisateur remplacent la décision automatique.
- Protection anti-répétition de 60 minutes.

### Niveau 3 — alertes
- Humidité < 15 % (critique) ou < 20 % (avertissement).
- Déclenchement d'un arrosage, manuel ou automatique.
- Échec de l'appel TTN (passage en données simulées).

### Niveau 4 — journalisation et visualisation
- 500 dernières mesures conservées en mémoire.
- Courbe des 60 derniers points (humidité et état de la pompe).
- Bouton « Refresh Now » pour lancer un cycle immédiat.

## Planification hebdomadaire

La moyenne glissante sur 7 jours est affichée dans la carte « Weekly Avg ».

| Humidité moyenne | Jours d'arrosage par semaine |
|---|---|
| < 15 % | 3 |
| 15 – 20 % | 2 |
| ≥ 20 % | 1 |

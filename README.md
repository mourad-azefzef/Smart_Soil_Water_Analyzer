# 🌱 Smart Soil & Water Analyzer

Projet d'électronique embarquée et d'IoT (ISET Charguia, Licence 3) : recommandation de cultures à partir du **pH** et de l'**EC** du sol, de la **qualité de l'eau d'irrigation** et du **profil N-P-K**.

Un ESP32 envoie les mesures du sol à une API FastAPI hébergée sur un Raspberry Pi. L'API applique des règles agronomiques (références FAO), calcule la salinité et classe les cultures grâce à un modèle d'apprentissage. Une application Flutter affiche les mesures et les recommandations.

![Schéma d'utilisation](affiche/schema_utilisation_reelle_1080x1080.png)

## Architecture

```
ESP32 (pH, EC simulés) --HTTP/JSON--> API FastAPI (Raspberry Pi) <--HTTP/JSON-- Application Flutter
                                      règles FAO + modèle IA + SQLite
```

## Structure du dépôt

| Dossier | Contenu |
| --- | --- |
| `code/backend/` | API FastAPI : `app/main.py` (routes, base SQLite), `app/analyse.py` (règles FAO, salinité), `app/modele.py` (modèle IA) |
| `code/flutter/` | Application mobile et web, fichier `lib/main.dart` |
| `code/esp32/` | Programme Arduino IDE pour l'ESP32 |
| `modele/` | Emplacement du modèle entraîné (généré, voir ci-dessous) |
| `rapport_et_documentation/` | Rapport (PDF et Word), documentation complète et figures |
| `affiche/` | Affiches et schéma de présentation du projet |

## Fonctionnalités

- Mesure du pH et de l'EC du sol (simulés par un encodeur KY-040 et un potentiomètre).
- Saisie de la qualité de l'eau d'irrigation (pH, EC) et du profil N-P-K du sol dans l'application.
- Calcul de la salinité et score d'adéquation pour **20 cultures**.
- Historique des mesures et des analyses.

### Principales routes de l'API

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/api/status` | État du serveur |
| POST | `/api/measurements/soil` | Envoi d'une mesure du sol (ESP32) |
| POST | `/api/measurements/water` | Saisie d'une mesure de l'eau |
| POST | `/api/soil/profile` | Saisie du profil N-P-K |
| GET | `/api/measurements/latest` | Dernières mesures |
| POST | `/api/analysis` | Lancer l'analyse et obtenir les recommandations |
| GET | `/api/analysis/history` | Historique des analyses |

Une fois l'API lancée, la documentation interactive est disponible sur `http://<adresse-du-serveur>:8001/docs`.

## Modèle d'apprentissage

Forêt aléatoire (`RandomForestRegressor`, scikit-learn) à 20 sorties, une par culture. Entrées : pH du sol, EC du sol, EC de l'eau, salinité calculée, niveaux N, P et K.

| Indicateur | Valeur |
| --- | --- |
| Exemples d'entraînement / de test | 9 600 / 2 400 |
| Erreur moyenne | 1,21 point |
| R² | 0,984 |

> Le jeu de données est **synthétique**, généré à partir des règles du projet : ces résultats mesurent la capacité du modèle à reproduire les règles, pas sa précision sur des mesures de terrain.

![Importance des variables](rapport_et_documentation/figures/fig_importance.png)

## Mise en route

### 1. API (Raspberry Pi ou PC)

```bash
cd code/backend
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python -m app.modele             # entraîne le modèle (une seule fois)
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

### 2. ESP32

1. Installer l'Arduino IDE, le support des cartes ESP32 et la bibliothèque **ArduinoJson 7**.
2. Ouvrir `code/esp32/Smart_Soil_and_Water_Analyser/Smart_Soil_and_Water_Analyser.ino`.
3. Renseigner `WIFI_SSID`, `WIFI_PASS` et `URL_SOL` (adresse IP du serveur), **sans publier votre mot de passe**.
4. Choisir **ESP32 Dev Module**, puis téléverser.

### 3. Application Flutter

1. Créer un projet : `flutter create smart_soil` puis `flutter pub add http`.
2. Remplacer `lib/main.dart` par `code/flutter/lib/main.dart`.
3. Remplacer la constante `serveur` par l'adresse du serveur.
4. Lancer : `flutter run -d chrome`.

## Limites

- Le pH et l'EC du sol sont **simulés** (encodeur et potentiomètre), sans capteur réel.
- Les plages de pH, les besoins N-P-K et les mois de semis sont approximatifs et doivent être validés par un agronome.
- Le modèle est entraîné sur des données synthétiques.

## Documentation

- [Rapport (PDF)](rapport_et_documentation/Rapport_Smart_Soil_Water_Analyzer_v2.pdf)
- [Documentation complète (PDF)](rapport_et_documentation/Projet_Smart_Soil_Water_Analyzer_documentation_complete.pdf)

## Auteur

Mourad Azefzef — [LinkedIn](https://www.linkedin.com/in/mourad-azefzef/) · [GitHub](https://github.com/mourad-azefzef)

Licence : MIT

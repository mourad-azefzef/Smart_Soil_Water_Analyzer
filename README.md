# Smart Soil & Water Analyzer

Projet d'électronique embarquée et d'IoT (ISET Charguia, Licence 3) : recommandation de cultures à partir du pH et de l'EC du sol, de la qualité de l'eau d'irrigation et du profil N-P-K.

## Contenu

| Dossier | Rôle |
| --- | --- |
| `backend/` | API FastAPI sur Raspberry Pi : règles FAO, salinité, modèle IA, base SQLite |
| `flutter/` | Application mobile et web (Flutter), fichier `lib/main.dart` |
| `esp32/` | Programme Arduino IDE pour l'ESP32 (encodeur pour le pH, potentiomètre pour l'EC) |
| `docs/` | Documentation complète du projet (PDF) |

## Mise en route rapide

1. **Raspberry Pi** : installer les dépendances dans un environnement virtuel (`fastapi`, `uvicorn`, `pydantic`, `scikit-learn`, `joblib`), copier `backend/app/` puis lancer `python -m app.modele` pour entraîner le modèle, et démarrer l'API sur le port 8001.
2. **ESP32** : renseigner le mot de passe Wi-Fi dans `WIFI_PASS`, puis téléverser avec Arduino IDE (ESP32 Dev Module, bibliothèque ArduinoJson 7).
3. **Application** : copier `flutter/lib/main.dart` dans le projet Flutter, puis lancer `flutter run -d chrome`.

L'adresse du serveur est configurée dans `serveur` (`flutter/lib/main.dart`) et `URL_SOL` (ESP32).

## Avertissement

Le pH et l'EC du sol sont simulés (encodeur et potentiomètre). Les plages de pH, les besoins N-P-K et les mois de semis sont approximatifs et doivent être validés. Le modèle est entraîné sur des données synthétiques.

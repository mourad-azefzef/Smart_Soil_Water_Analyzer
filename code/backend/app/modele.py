"""Modèle d'apprentissage qui prédit le score d'adéquation de chaque culture.

Type      : forêt aléatoire (RandomForestRegressor, scikit-learn), 20 sorties.
Entrées   : pH du sol, EC du sol, EC de l'eau, salinité calculée, niveaux N, P et K.
Données   : jeu SYNTHETIQUE, généré à partir des règles de analyse.py
            (références FAO). Ce ne sont pas des mesures de terrain.
Evaluation: 20 % des exemples sont gardés pour le test (erreur moyenne, R2).

Entraînement :  .venv/bin/python -m app.modele
"""

import json
import random
from pathlib import Path

from app import analyse as regles

DOSSIER = Path(__file__).resolve().parent.parent
FICHIER_MODELE = DOSSIER / "modele_cultures.joblib"
FICHIER_METRIQUES = DOSSIER / "modele_cultures.json"
CULTURES = list(regles.CULTURES)
N_EXEMPLES = 12000

_modele = None
_metriques = None


def _scores_regles(ph, ecw, ec_sol, n, p, k):
    """Score de chaque culture selon les règles : sert d'étiquette d'entraînement."""
    sol = {"soil_ph": ph, "soil_ec_ds_m": ec_sol, "timestamp": "", "source": "train"}
    eau = {"water_ph": 7.0, "water_ec_us_cm": ecw * 1000, "timestamp": "", "source": "train"}
    profil = {"n_level": n, "p_level": p, "k_level": k}
    r = regles.analyser(sol, eau, profil, 1)
    par_culture = {c["crop"]: c["score"] for c in r["ranking"]}
    return [par_culture[c] for c in CULTURES], r["salinity"]["ece_ds_m"]


def generer_donnees(n_exemples=N_EXEMPLES, graine=0):
    alea = random.Random(graine)
    X, Y = [], []
    for _ in range(n_exemples):
        ph = round(alea.uniform(4.0, 9.5), 1)
        ecw = round(alea.uniform(0.0, 8.0), 2)
        ec_sol = round(alea.uniform(0.0, 15.0), 1)   # le potentiomètre donne toujours une valeur
        n, p, k = alea.randint(0, 2), alea.randint(0, 2), alea.randint(0, 2)
        scores, ece = _scores_regles(ph, ecw, ec_sol, n, p, k)
        X.append([ph, ecw, ece, n, p, k])
        Y.append(scores)
    return X, Y


def entrainer():
    import joblib
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, r2_score
    from sklearn.model_selection import train_test_split

    X, Y = generer_donnees()
    X_app, X_test, Y_app, Y_test = train_test_split(X, Y, test_size=0.2, random_state=0)
    modele = RandomForestRegressor(n_estimators=40, min_samples_leaf=2,
                                   random_state=0, n_jobs=2)
    modele.fit(X_app, Y_app)
    prediction = modele.predict(X_test)
    metriques = {
        "type": "RandomForestRegressor (scikit-learn)",
        "donnees": "jeu synthétique généré à partir des règles FAO du projet",
        "exemples_entrainement": len(X_app),
        "exemples_test": len(X_test),
        "erreur_moyenne_points": round(float(mean_absolute_error(Y_test, prediction)), 2),
        "r2": round(float(r2_score(Y_test, prediction)), 4),
    }
    joblib.dump(modele, FICHIER_MODELE, compress=3)
    FICHIER_METRIQUES.write_text(json.dumps(metriques, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    return metriques


def charger():
    """Charge le modèle s'il existe. Renvoie True si le modèle est disponible."""
    global _modele, _metriques
    if _modele is None and FICHIER_MODELE.exists():
        import joblib
        _modele = joblib.load(FICHIER_MODELE)
        _metriques = json.loads(FICHIER_METRIQUES.read_text(encoding="utf-8"))
    return _modele is not None


def analyser(sol, eau, profil=None, mois=None):
    """Même résultat que les règles, mais les scores viennent du modèle entraîné."""
    r = regles.analyser(sol, eau, profil, mois)
    if not charger():
        r["model"] = {"used": False, "raison": "modèle non entraîné : scores calculés par les règles"}
        return r

    niveau = regles.NIVEAUX.index
    entree = [[r["soil"]["ph"], r["water"]["ec_us_cm"] / 1000.0, r["salinity"]["ece_ds_m"],
               niveau(r["soil"]["n_level"]), niveau(r["soil"]["p_level"]),
               niveau(r["soil"]["k_level"])]]
    prediction = dict(zip(CULTURES, _modele.predict(entree)[0]))

    for c in r["ranking"]:
        c["rule_score"] = c["score"]
        c["score"] = max(0, min(100, round(float(prediction[c["crop"]]))))
        c["rating"] = regles.appreciation(c["score"])
    r["ranking"].sort(key=lambda c: (-c["score"], c["crop"]))

    conseillees = [c for c in r["ranking"] if c["score"] >= 80 and c["in_season"]]
    hors_saison = [c for c in r["ranking"] if c["score"] >= 80 and not c["in_season"]]
    r["combined_crops"] = [c["crop"] for c in conseillees]
    r["out_of_season_crops"] = [c["crop"] for c in hors_saison]

    conseil = (f"Sol {r['soil']['ph_class']} (pH {r['soil']['ph']}), "
               f"{r['soil']['salinite'] or 'salinité inconnue'}. "
               f"Eau à {round(r['water']['ec_us_cm'])} µS/cm : "
               f"restriction {r['water']['restriction']}. ")
    if conseillees:
        conseil += (f"Cultures conseillées en {r['month']} : "
                    + ", ".join(f"{c['crop']} ({c['score']} %)" for c in conseillees[:5]) + ".")
    else:
        conseil += f"Aucune culture bien adaptée à semer ou planter en {r['month']}."
    if hors_saison:
        conseil += (" Bien adaptées mais hors période : "
                    + ", ".join(c["crop"] for c in hors_saison[:5]) + ".")
    r["advice"] = conseil
    r["model"] = {"used": True, **_metriques}
    r["warnings"].append(
        "Scores prédits par un modèle entraîné sur des données synthétiques, pas sur des mesures de terrain")
    return r


if __name__ == "__main__":
    print("Entraînement en cours, patientez...")
    resultat = entrainer()
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    print("Modèle enregistré dans", FICHIER_MODELE)

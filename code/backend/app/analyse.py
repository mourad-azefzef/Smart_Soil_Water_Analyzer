"""Analyse sol + eau, version 3.

Entrées du sol : pH (encodeur), EC du sol en dS/m (potentiomètre) et profil N-P-K
saisi dans l'application.

Ce qui est sourcé :
  - tolérance au sel : FAO, Irrigation and Drainage Paper 29 (Ayers et Westcot,
    1985), tableau 4. Les cinq valeurs "sel" sont la salinité du sol (ECe, dS/m)
    pour un rendement potentiel de 100, 90, 75, 50 et 0 %.
  - relation ECe = 1,5 x ECw (fraction de lessivage de 15 à 20 %), même source.
  - restriction d'usage de l'eau (0,7 et 3,0 dS/m) et pH normal 6,5 à 8,4 :
    FAO, tableau des directives de qualité de l'eau d'irrigation.
  - classes de salinité du sol (0-2, 2-4, 4-8, 8-16, >16 dS/m) : règle de base
    de Richards (USDA Agriculture Handbook 60, 1954).

Ce qui est approximatif et doit être validé (enseignant ou source agronomique) :
  - les plages de pH du sol, les besoins N-P-K et les mois de semis/plantation.
"""

from datetime import datetime

NIVEAUX = ["faible", "moyen", "élevé"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
RENDEMENTS = [100, 90, 75, 50, 0]

# nom : pH min, pH max, besoins (N, P, K) de 0 à 2, mois de semis/plantation,
#       ECe (dS/m) à 100/90/75/50/0 % de rendement (None = non chiffré par la FAO)
CULTURES = {
    "orge":            (6.0, 8.0, (1, 1, 1), [10, 11, 12],          [8.0, 10, 13, 18, 28]),
    "blé tendre":      (6.0, 7.5, (2, 1, 1), [11, 12],              [6.0, 7.4, 9.5, 13, 20]),
    "blé dur":         (6.0, 7.5, (2, 1, 1), [11, 12],              [5.7, 7.6, 10, 15, 24]),
    "maïs":            (5.8, 7.5, (2, 1, 2), [3, 4, 5, 6],          [1.7, 2.5, 3.8, 5.9, 10]),
    "fève":            (6.0, 7.5, (0, 1, 1), [10, 11, 12],          [1.5, 2.6, 4.2, 6.8, 12]),
    "haricot":         (6.0, 7.0, (0, 1, 1), [3, 4, 5, 8, 9],       [1.0, 1.5, 2.3, 3.6, 6.3]),
    "tomate":          (6.0, 7.0, (2, 2, 2), [2, 3, 4, 5, 7, 8],    [2.5, 3.5, 5.0, 7.6, 13]),
    "pomme de terre":  (5.0, 6.5, (2, 2, 2), [1, 2, 3, 8, 9],       [1.7, 2.5, 3.8, 5.9, 10]),
    "piment":          (6.0, 7.0, (2, 1, 2), [3, 4, 5],             [1.5, 2.2, 3.3, 5.1, 8.6]),
    "oignon":          (6.0, 7.0, (1, 1, 1), [10, 11, 12, 1, 2],    [1.2, 1.8, 2.8, 4.3, 7.4]),
    "carotte":         (6.0, 7.0, (1, 1, 2), [9, 10, 11, 12, 1, 2, 3], [1.0, 1.7, 2.8, 4.6, 8.1]),
    "laitue":          (6.0, 7.0, (2, 1, 1), [9, 10, 11, 12, 1, 2, 3], [1.3, 2.1, 3.2, 5.1, 9.0]),
    "concombre":       (6.0, 7.0, (2, 1, 2), [3, 4, 5, 6],          [2.5, 3.3, 4.4, 6.3, 10]),
    "courgette":       (6.0, 7.5, (2, 1, 2), [3, 4, 5, 6, 8, 9],    [4.7, 5.8, 7.4, 10, 15]),
    "luzerne":         (6.5, 8.0, (0, 2, 2), [3, 4, 9, 10, 11],     [2.0, 3.4, 5.4, 8.8, 16]),
    "palmier dattier": (7.0, 8.5, (1, 1, 2), [3, 4, 5],             [4.0, 6.8, 11, 18, 32]),
    "vigne":           (6.0, 7.5, (1, 1, 2), [12, 1, 2, 3],         [1.5, 2.5, 4.1, 6.7, 12]),
    "oranger":         (6.0, 7.5, (2, 1, 2), [2, 3, 4],             [1.7, 2.3, 3.3, 4.8, 8.0]),
    "amandier":        (6.5, 8.0, (1, 1, 1), [12, 1, 2],            [1.5, 2.0, 2.8, 4.1, 6.8]),
    "olivier":         (6.5, 8.5, (1, 1, 2), [11, 12, 1, 2, 3],     None),
}

ELEMENTS = ["azote (N)", "phosphore (P)", "potassium (K)"]

# Règle de base de salinité du sol (EC du sol en dS/m)
CLASSES_SALINITE = [
    (2.0, "non salin"),
    (4.0, "peu salin"),
    (8.0, "modérément salin"),
    (16.0, "fortement salin"),
]


def classe_salinite(ec_ds_m):
    """Renvoie la classe de salinité du sol à partir de son EC (dS/m)."""
    if ec_ds_m is None:
        return None
    for seuil, nom in CLASSES_SALINITE:
        if ec_ds_m < seuil:
            return nom
    return "très fortement salin"


def classe_ph(ph):
    return "acide" if ph < 6.0 else "proche du neutre" if ph <= 7.5 else "alcalin"


def score_ph(ph, ph_min, ph_max):
    """100 dans la plage favorable, puis baisse linéaire jusqu'à 0 à 1,5 unité."""
    if ph_min <= ph <= ph_max:
        return 100.0
    ecart = ph_min - ph if ph < ph_min else ph - ph_max
    return max(0.0, 100.0 - 100.0 * ecart / 1.5)


def rendement_sel(ece, points):
    """Rendement potentiel (%) par interpolation dans le tableau 4 de la FAO."""
    if ece <= points[0]:
        return 100.0
    if ece >= points[-1]:
        return 0.0
    for i in range(len(points) - 1):
        x1, x2 = points[i], points[i + 1]
        if x1 <= ece <= x2:
            y1, y2 = RENDEMENTS[i], RENDEMENTS[i + 1]
            return y1 + (y2 - y1) * (ece - x1) / (x2 - x1)
    return 0.0


def appreciation(score):
    if score >= 80:
        return "bien adaptée"
    if score >= 50:
        return "possible avec précautions"
    return "déconseillée"


def analyser(sol, eau, profil=None, mois=None):
    """sol : dernière mesure du sol (pH, EC du sol).
    eau : dernière mesure de l'eau.
    profil : dernier profil N-P-K saisi, ou None."""
    maintenant = datetime.now()
    mois = mois or maintenant.month
    ph_sol = sol["soil_ph"]
    ec_sol = sol.get("soil_ec_ds_m")
    classe_sol = classe_salinite(ec_sol)
    avertissements = []

    # --- Niveaux N, P, K (profil saisi uniquement) ---
    if profil:
        niveaux = (profil["n_level"], profil["p_level"], profil["k_level"])
        origine_npk = "profil saisi"
    else:
        niveaux = (1, 1, 1)
        origine_npk = "non saisi (moyen supposé)"
        avertissements.append(
            "Profil N-P-K non saisi : niveau moyen supposé pour N, P et K")

    # --- Salinité ---
    ecw = eau["water_ec_us_cm"] / 1000.0          # µS/cm -> dS/m
    ece = 1.5 * ecw                               # FAO : ECe = 1,5 x ECw
    origine_sel = "eau d'irrigation (ECe = 1,5 x ECw)"
    if ec_sol is not None and ec_sol > ece:
        ece = ec_sol
        origine_sel = "EC du sol mesurée"

    if ecw < 0.7:
        restriction = "aucune"
    elif ecw <= 3.0:
        restriction = "légère à modérée"
    else:
        restriction = "sévère"

    ph_eau_normal = 6.5 <= eau["water_ph"] <= 8.4
    if not ph_eau_normal:
        avertissements.append("pH de l'eau hors de la plage normale (6,5 à 8,4)")
    if sol.get("source") == "simulated":
        avertissements.append("Valeurs du sol simulées (ESP32), pas une mesure réelle")
    avertissements.append(
        "Plages de pH, besoins N-P-K et périodes de semis approximatifs, à valider ; "
        "tolérance au sel d'après la FAO")

    # --- Score de chaque culture ---
    classement = []
    for nom, (ph_min, ph_max, besoins, mois_semis, sel) in CULTURES.items():
        limites, apports = [], []

        s_ph = score_ph(ph_sol, ph_min, ph_max)
        if s_ph < 100:
            sens = "trop acide" if ph_sol < ph_min else "trop alcalin"
            limites.append(f"sol {sens} (pH {ph_sol}, favorable de {ph_min} à {ph_max})")

        if sel is None:
            s_sel, rendement, rendement_eau = 100.0, None, None
            if ecw > 3.0:
                s_sel = 79.0
                limites.append("eau très salée ; tolérance au sel modérée, non chiffrée par la FAO")
        else:
            rendement = round(rendement_sel(ece, sel))
            rendement_eau = round(rendement_sel(1.5 * ecw, sel))
            s_sel = float(rendement)
            if rendement < 100:
                limites.append(f"salinité : rendement potentiel estimé à {rendement} %")

        penalite = 0
        for element, besoin, dispo in zip(ELEMENTS, besoins, niveaux):
            if dispo < besoin:
                penalite += 8 * (besoin - dispo)
                apports.append(f"apport en {element} : niveau {NIVEAUX[dispo]}, besoin {NIVEAUX[besoin]}")

        score = max(0, round(min(s_ph, s_sel) - penalite))
        en_saison = mois in mois_semis
        classement.append({
            "crop": nom,
            "score": score,
            "rating": appreciation(score),
            "ph_score": round(s_ph),
            "yield_potential": rendement,
            "water_yield": rendement_eau,
            "in_season": en_saison,
            "sowing_months": [MOIS[m - 1] for m in mois_semis],
            "limits": limites,
            "fertilisation": apports,
        })

    classement.sort(key=lambda c: (-c["score"], c["crop"]))

    cultures_sol = [c["crop"] for c in classement if c["ph_score"] >= 80]
    cultures_eau = [c["crop"] for c in classement
                    if (c["water_yield"] is None and ecw <= 3.0)
                    or (c["water_yield"] or 0) >= 90]
    conseillees = [c for c in classement if c["score"] >= 80 and c["in_season"]]
    hors_saison = [c for c in classement if c["score"] >= 80 and not c["in_season"]]

    conseil = (f"Sol {classe_ph(ph_sol)} (pH {ph_sol}), {classe_sol or 'salinité inconnue'}. "
               f"Eau à {round(eau['water_ec_us_cm'])} µS/cm : restriction {restriction}. ")
    if conseillees:
        conseil += (f"Cultures conseillées en {MOIS[mois - 1]} : "
                    + ", ".join(f"{c['crop']} ({c['score']} %)" for c in conseillees[:5]) + ".")
    else:
        conseil += f"Aucune culture bien adaptée à semer ou planter en {MOIS[mois - 1]}."
    if hors_saison:
        conseil += (" Bien adaptées mais hors période : "
                    + ", ".join(c["crop"] for c in hors_saison[:5]) + ".")

    return {
        "timestamp": maintenant.isoformat(timespec="seconds"),
        "month": MOIS[mois - 1],
        "soil": {
            "ph": ph_sol, "ph_class": classe_ph(ph_sol),
            "ec_ds_m": ec_sol, "salinite": classe_sol,
            "n_level": NIVEAUX[niveaux[0]], "p_level": NIVEAUX[niveaux[1]],
            "k_level": NIVEAUX[niveaux[2]], "npk_origin": origine_npk,
            "measured_at": sol["timestamp"], "source": sol["source"],
            "suitable_crops": cultures_sol,
        },
        "water": {
            "ph": eau["water_ph"],
            "ph_status": "normal" if ph_eau_normal else "hors plage",
            "ec_us_cm": eau["water_ec_us_cm"], "restriction": restriction,
            "measured_at": eau["timestamp"], "source": eau["source"],
            "irrigable_crops": cultures_eau,
        },
        "salinity": {"ece_ds_m": round(ece, 2), "origin": origine_sel, "classe": classe_sol},
        "combined_crops": [c["crop"] for c in conseillees],
        "out_of_season_crops": [c["crop"] for c in hors_saison],
        "ranking": classement,
        "advice": conseil,
        "warnings": avertissements,
    }

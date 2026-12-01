"""Smart Soil & Water Analyzer - API du Raspberry Pi (version 3).

Le sol envoie son pH (encodeur) et son EC (potentiomètre). La salinité est
calculée ici par une règle de base. Le profil N-P-K est saisi dans l'application.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.analyse import NIVEAUX, classe_salinite
from app.modele import analyser

DB_PATH = Path(__file__).resolve().parent.parent / "mesures.db"
CODES = {"faible": 0, "moyen": 1, "eleve": 2}


def executer(sql, params=(), lire=False):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(sql, params)
        if lire:
            return [dict(r) for r in cur.fetchall()]
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def ajouter_colonne(table, colonne, type_sql):
    """Ajoute une colonne si elle n'existe pas (migration de la base existante)."""
    existantes = [l["name"] for l in executer(f"PRAGMA table_info({table})", lire=True)]
    if colonne not in existantes:
        executer(f"ALTER TABLE {table} ADD COLUMN {colonne} {type_sql}")


def init_db():
    executer("""CREATE TABLE IF NOT EXISTS soil_measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        device_id TEXT NOT NULL,
        soil_ph_raw INTEGER, soil_ph REAL,
        source TEXT NOT NULL DEFAULT 'simulated')""")
    ajouter_colonne("soil_measurements", "ec_raw", "INTEGER")
    ajouter_colonne("soil_measurements", "soil_ec_ds_m", "REAL")
    ajouter_colonne("soil_measurements", "salinite", "TEXT")
    executer("""CREATE TABLE IF NOT EXISTS water_measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        water_ph REAL NOT NULL,
        water_ec_us_cm REAL NOT NULL,
        note TEXT,
        source TEXT NOT NULL DEFAULT 'manual')""")
    executer("""CREATE TABLE IF NOT EXISTS soil_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        n_level INTEGER NOT NULL,
        p_level INTEGER NOT NULL,
        k_level INTEGER NOT NULL,
        note TEXT,
        source TEXT NOT NULL DEFAULT 'manual')""")
    executer("""CREATE TABLE IF NOT EXISTS analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        result TEXT NOT NULL)""")


class MesureSol(BaseModel):
    device_id: str
    soil_ph_raw: int = Field(ge=0, le=4095)
    soil_ph: float = Field(ge=0, le=14)
    ec_raw: int = Field(ge=0, le=4095)
    soil_ec_ds_m: float = Field(ge=0, le=50)


class MesureEau(BaseModel):
    water_ph: float = Field(ge=0, le=14)
    water_ec_us_cm: float = Field(ge=0)
    timestamp: Optional[datetime] = None
    note: Optional[str] = None


Niveau = Literal["faible", "moyen", "eleve"]


class ProfilSol(BaseModel):
    n_level: Niveau
    p_level: Niveau
    k_level: Niveau
    note: Optional[str] = None


app = FastAPI(title="Smart Soil & Water Analyzer", version="3.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
init_db()


def dernier_profil():
    lignes = executer("SELECT * FROM soil_profiles ORDER BY id DESC LIMIT 1", lire=True)
    return lignes[0] if lignes else None


def profil_lisible(p):
    if not p:
        return None
    return {**p, "n_label": NIVEAUX[p["n_level"]], "p_label": NIVEAUX[p["p_level"]],
            "k_label": NIVEAUX[p["k_level"]]}


@app.get("/")
def accueil():
    return {"projet": "Smart Soil & Water Analyzer", "version": "3.0", "status": "online"}


@app.get("/api/status")
def status():
    return {"status": "ok", "heure": datetime.now().isoformat(timespec="seconds")}


@app.post("/api/measurements/soil")
def recevoir_sol(m: MesureSol):
    maintenant = datetime.now().isoformat(timespec="seconds")
    salinite = classe_salinite(m.soil_ec_ds_m)
    id_ = executer(
        "INSERT INTO soil_measurements (timestamp, device_id, soil_ph_raw, soil_ph, "
        "ec_raw, soil_ec_ds_m, salinite) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (maintenant, m.device_id, m.soil_ph_raw, m.soil_ph,
         m.ec_raw, m.soil_ec_ds_m, salinite))
    return {"enregistre": True, "id": id_, "timestamp": maintenant, "salinite": salinite}


@app.post("/api/measurements/water")
def recevoir_eau(m: MesureEau):
    moment = (m.timestamp or datetime.now()).isoformat(timespec="seconds")
    id_ = executer(
        "INSERT INTO water_measurements (timestamp, water_ph, water_ec_us_cm, note) VALUES (?, ?, ?, ?)",
        (moment, m.water_ph, m.water_ec_us_cm, m.note))
    return {"enregistre": True, "id": id_, "timestamp": moment}


@app.post("/api/soil/profile")
def recevoir_profil(p: ProfilSol):
    maintenant = datetime.now().isoformat(timespec="seconds")
    id_ = executer(
        "INSERT INTO soil_profiles (timestamp, n_level, p_level, k_level, note) VALUES (?, ?, ?, ?, ?)",
        (maintenant, CODES[p.n_level], CODES[p.p_level], CODES[p.k_level], p.note))
    return {"enregistre": True, "id": id_, "timestamp": maintenant}


@app.get("/api/soil/profile/latest")
def lire_profil():
    p = dernier_profil()
    if not p:
        raise HTTPException(404, "Aucun profil du sol enregistré")
    return profil_lisible(p)


@app.get("/api/measurements/latest")
def dernieres():
    sol = executer("SELECT * FROM soil_measurements ORDER BY id DESC LIMIT 1", lire=True)
    eau = executer("SELECT * FROM water_measurements ORDER BY id DESC LIMIT 1", lire=True)
    return {"soil": sol[0] if sol else None, "water": eau[0] if eau else None,
            "profile": profil_lisible(dernier_profil())}


@app.get("/api/measurements/history")
def historique(limit: int = 50):
    limit = max(1, min(limit, 500))
    return {
        "soil": executer("SELECT * FROM soil_measurements ORDER BY id DESC LIMIT ?", (limit,), lire=True),
        "water": executer("SELECT * FROM water_measurements ORDER BY id DESC LIMIT ?", (limit,), lire=True),
    }


@app.post("/api/analysis")
def lancer_analyse(month: Optional[int] = None):
    """month : 1 à 12 pour simuler une autre période ; par défaut, le mois en cours."""
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(422, "month doit être entre 1 et 12")
    d = dernieres()
    if not d["soil"] or not d["water"]:
        raise HTTPException(404, "Il faut au moins une mesure du sol et une mesure de l'eau")
    resultat = analyser(d["soil"], d["water"], dernier_profil(), month)
    resultat["id"] = executer(
        "INSERT INTO analyses (timestamp, result) VALUES (?, ?)",
        (resultat["timestamp"], json.dumps(resultat, ensure_ascii=False)))
    return resultat


@app.get("/api/analysis/latest")
def derniere_analyse():
    lignes = executer("SELECT * FROM analyses ORDER BY id DESC LIMIT 1", lire=True)
    if not lignes:
        raise HTTPException(404, "Aucune analyse enregistrée")
    return {**json.loads(lignes[0]["result"]), "id": lignes[0]["id"]}


@app.get("/api/analysis/history")
def historique_analyses(limit: int = 20):
    limit = max(1, min(limit, 200))
    lignes = executer("SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,), lire=True)
    return [{**json.loads(l["result"]), "id": l["id"]} for l in lignes]

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import json, os, time
from datetime import datetime

# ─────────────────────────────────────────────────────────────
# Módulo 3 — Persistência e Deploy
#
# O que mudou em relação ao M2:
#   ✓ Dados salvos em arquivo JSON (sobrevivem ao restart)
#   ✓ API pronta para deploy (host/port via variável de ambiente)
#   ✓ Endpoint /status com info do ambiente (local vs produção)
#   ✗ Race condition ainda existe — isso é intencional
#      A turma vai perceber que persistência ≠ consistência
# ─────────────────────────────────────────────────────────────

app = FastAPI(
    title="CineOrdem — Módulo 3",
    description="""
## Ordem Dev · Módulo 3 — Persistência e Deploy

A mesma API do M2. Mas agora os dados sobrevivem ao terminal.

### O que é novo
- Reservas salvas em `reservations.json`
- Feche o servidor. Abra de novo. Os dados continuam lá.
- API publicada em produção com URL acessível de qualquer lugar

### Experimento do módulo
1. Faça uma reserva
2. Feche o servidor (Ctrl+C)
3. Suba de novo (uvicorn main:app --reload)
4. GET /reservations — os dados ainda estão lá
""",
    version="3.0.0"
)

DB_FILE = "reservations.json"


def load_db() -> dict:
    if not os.path.exists(DB_FILE):
        return _default_db()
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_db(data: dict) -> None:
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _default_db() -> dict:
    return {
        "sessions": [
            {
                "id": "sess-1",
                "movie": "Homem-Aranha: Sem Volta pra Casa",
                "date": "2025-06-10",
                "time": "19:00",
                "seats": [
                    {"id": "A1", "available": True},
                    {"id": "A2", "available": True},
                    {"id": "A3", "available": True},
                    {"id": "A4", "available": True},
                    {"id": "A5", "available": True},
                ]
            },
            {
                "id": "sess-2",
                "movie": "Homem-Aranha: Sem Volta pra Casa",
                "date": "2025-06-10",
                "time": "21:30",
                "seats": [
                    {"id": "B1", "available": True},
                    {"id": "B2", "available": True},
                    {"id": "B3", "available": True},
                    {"id": "B4", "available": True},
                    {"id": "B5", "available": True},
                ]
            }
        ],
        "reservations": [],
        "meta": {
            "created_at": datetime.now().isoformat(),
            "total_resets": 0
        }
    }


if not os.path.exists(DB_FILE):
    save_db(_default_db())


class ReserveRequest(BaseModel):
    session_id: str
    seat_id: str
    user_name: str


@app.get("/status", summary="🟢 Status da API e do ambiente")
def status():
    db = load_db()
    env = os.getenv("ENVIRONMENT", "local")
    return {
        "status": "online",
        "environment": env,
        "version": "modulo-3",
        "db_file": DB_FILE,
        "db_exists": os.path.exists(DB_FILE),
        "total_reservations": len(db["reservations"]),
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/sessions", summary="Lista as sessões disponíveis")
def get_sessions():
    db = load_db()
    return db["sessions"]


@app.get("/sessions/{session_id}/seats", summary="Ver assentos de uma sessão")
def get_seats(session_id: str):
    db = load_db()
    session = next((s for s in db["sessions"] if s["id"] == session_id), None)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    return {
        "session": session["movie"],
        "time": session["time"],
        "seats": session["seats"]
    }


@app.post("/reserve", summary="Reservar um assento", status_code=201)
def reserve_seat(req: ReserveRequest):
    db = load_db()
    session = next((s for s in db["sessions"] if s["id"] == req.session_id), None)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    seat = next((s for s in session["seats"] if s["id"] == req.seat_id), None)
    if not seat:
        raise HTTPException(status_code=404, detail="Assento não encontrado")
    if not seat["available"]:
        raise HTTPException(status_code=409, detail="Assento já reservado")

    # ⚠️ Race condition ainda existe aqui.
    # Persistência resolve "dados sumindo no restart".
    # Consistência sob concorrência é outro problema — vem depois.
    time.sleep(0.3)

    seat["available"] = False
    reservation = {
        "id": f"res-{len(db['reservations']) + 1}",
        "user": req.user_name,
        "session_id": req.session_id,
        "seat_id": req.seat_id,
        "movie": session["movie"],
        "time": session["time"],
        "created_at": datetime.now().isoformat(),
    }
    db["reservations"].append(reservation)
    save_db(db)
    return {"message": "Reserva confirmada!", "reservation": reservation}


@app.get("/reservations", summary="Ver todas as reservas feitas")
def get_reservations():
    db = load_db()
    return {
        "total": len(db["reservations"]),
        "reservations": db["reservations"],
        "persisted": True,
        "db_file": DB_FILE,
    }


@app.delete("/reservations/{reservation_id}", summary="Cancelar uma reserva")
def cancel_reservation(reservation_id: str):
    db = load_db()
    reservation = next(
        (r for r in db["reservations"] if r["id"] == reservation_id), None
    )
    if not reservation:
        raise HTTPException(status_code=404, detail="Reserva não encontrada")
    db["reservations"] = [r for r in db["reservations"] if r["id"] != reservation_id]
    for session in db["sessions"]:
        if session["id"] == reservation["session_id"]:
            for seat in session["seats"]:
                if seat["id"] == reservation["seat_id"]:
                    seat["available"] = True
    save_db(db)
    return {"message": "Reserva cancelada"}


@app.post("/reset", summary="🔄 Reseta banco de dados para nova rodada")
def reset_db():
    db = _default_db()
    db["meta"]["total_resets"] = load_db().get("meta", {}).get("total_resets", 0) + 1
    save_db(db)
    return {
        "message": "Banco resetado. 5 assentos disponíveis em cada sessão.",
        "total_resets": db["meta"]["total_resets"],
    }

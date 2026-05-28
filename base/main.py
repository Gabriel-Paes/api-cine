from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import json, os, time

app = FastAPI(
    title="CineOrdem — API de Ingressos",
    description="""
## Bem-vindo ao Módulo 2 — Ordem Dev

Esta API simula um sistema de compra de ingressos online.

> **Missão:** Tente reservar um ingresso para a sessão do Homem-Aranha.
> Parece simples. Mas tente fazer isso com 10 pessoas ao mesmo tempo.

### Rotas disponíveis
- `GET /sessions` — lista as sessões disponíveis
- `GET /sessions/{id}/seats` — vê os assentos de uma sessão
- `POST /reserve` — tenta reservar um assento
- `GET /reservations` — lista todas as reservas feitas
- `DELETE /reservations/{id}` — cancela uma reserva
""",
    version="1.0.0"
)

DB_FILE = "data.json"

# ---------- helpers ----------

def load_db():
    if not os.path.exists(DB_FILE):
        return default_db()
    try:
        with open(DB_FILE) as f:
            return json.load(f)
    except json.JSONDecodeError:
        # ⚠️ arquivo corrompido por escritas simultâneas — consequência da race condition
        data = default_db()
        save_db(data)
        return data

def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def default_db():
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
                    {"id": "A5", "available": True}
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
                    {"id": "B5", "available": True}
                ]
            }
        ],
        "reservations": []
    }

# Inicializa o banco na primeira vez
if not os.path.exists(DB_FILE):
    save_db(default_db())

# ---------- models ----------

class ReserveRequest(BaseModel):
    session_id: str
    seat_id: str
    user_name: str

# ---------- routes ----------

@app.get("/sessions", summary="Lista todas as sessões disponíveis")
def get_sessions():
    db = load_db()
    return db["sessions"]


@app.get("/sessions/{session_id}/seats", summary="Ver assentos de uma sessão")
def get_seats(session_id: str):
    db = load_db()
    session = next((s for s in db["sessions"] if s["id"] == session_id), None)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    # ⚠️  PROBLEMA AQUI: Nenhum controle de quem está olhando os assentos.
    # Qualquer número de usuários pode ver e tentar reservar ao mesmo tempo.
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

    # ⚠️  PROBLEMA AQUI: verificamos disponível e depois salvamos.
    # Entre o check e o save, outro usuário pode fazer a mesma coisa.
    # Isso se chama race condition — e é exatamente o que vai acontecer agora.
    if not seat["available"]:
        raise HTTPException(status_code=409, detail="Assento já reservado")

    # Simula um processamento lento (pagamento, validação, etc.)
    time.sleep(0.5)

    seat["available"] = False

    reservation = {
        "id": f"res-{len(db['reservations']) + 1}",
        "user": req.user_name,
        "session_id": req.session_id,
        "seat_id": req.seat_id,
        "movie": session["movie"],
        "time": session["time"]
    }
    db["reservations"].append(reservation)
    save_db(db)

    return {"message": "Reserva confirmada!", "reservation": reservation}


@app.get("/reservations", summary="Lista todas as reservas")
def get_reservations():
    db = load_db()
    return {
        "total": len(db["reservations"]),
        "reservations": db["reservations"]
    }


@app.delete("/reservations/{reservation_id}", summary="Cancela uma reserva")
def cancel_reservation(reservation_id: str):
    db = load_db()
    reservation = next((r for r in db["reservations"] if r["id"] == reservation_id), None)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reserva não encontrada")

    db["reservations"] = [r for r in db["reservations"] if r["id"] != reservation_id]

    # Libera o assento
    for session in db["sessions"]:
        if session["id"] == reservation["session_id"]:
            for seat in session["seats"]:
                if seat["id"] == reservation["seat_id"]:
                    seat["available"] = True

    save_db(db)
    return {"message": "Reserva cancelada com sucesso"}


@app.post("/reset", summary="🔄 Reseta o banco de dados (use entre testes)")
def reset_db():
    save_db(default_db())
    return {"message": "Banco resetado. 5 assentos disponíveis em cada sessão."}

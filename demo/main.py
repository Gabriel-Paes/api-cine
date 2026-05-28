from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import json, os, time, threading
from datetime import datetime

app = FastAPI(
    title="CineOrdem — API de Ingressos (versão demo)",
    description="""
## Ordem Dev — Módulo 2 | Versão Demonstração

Esta é a versão usada pelo professor durante a aula.

Contém o **mesmo problema de concorrência** do código base,
mas com logs visíveis e o endpoint `/battle` para demonstração ao vivo.

> Escaneie o QR code, entre na batalha, e veja o que acontece.
""",
    version="2.0.0-demo"
)

DB_FILE = "data_demo.json"
LOG = []

_battle_lock = threading.Lock()
_battle = {"waiting": [], "results": [], "active": False}

_db_write_lock = threading.Lock()
_res_id_lock = threading.Lock()
_res_id = [0]

# ---------- helpers ----------

def log(msg: str):
    entry = f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}"
    LOG.append(entry)
    print(entry)

def load_db():
    if not os.path.exists(DB_FILE):
        return default_db()
    try:
        with open(DB_FILE) as f:
            return json.load(f)
    except json.JSONDecodeError:
        log("⚠️  banco corrompido por escritas simultâneas — reinicializando")
        data = default_db()
        save_db(data)
        return data

def save_db(data):
    with _db_write_lock:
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

def _init_db():
    if not os.path.exists(DB_FILE):
        save_db(default_db())
        return
    try:
        with open(DB_FILE) as f:
            data = json.load(f)
            _res_id[0] = len(data.get("reservations", []))
    except json.JSONDecodeError:
        save_db(default_db())

_init_db()

# ---------- models ----------

class ReserveRequest(BaseModel):
    session_id: str
    seat_id: str
    user_name: str

class BattleJoinRequest(BaseModel):
    user_name: str

# ---------- routes ----------

@app.get("/sessions", summary="Lista todas as sessões")
def get_sessions():
    db = load_db()
    return db["sessions"]


@app.get("/sessions/{session_id}/seats", summary="Ver assentos")
def get_seats(session_id: str):
    db = load_db()
    log(f"GET /seats — sessão {session_id} sendo consultada")

    session = next((s for s in db["sessions"] if s["id"] == session_id), None)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    available = [s for s in session["seats"] if s["available"]]
    log(f"  → {len(available)} assentos disponíveis retornados")

    return {
        "session": session["movie"],
        "time": session["time"],
        "seats": session["seats"]
    }


@app.post("/reserve", summary="Reservar assento", status_code=201)
def reserve_seat(req: ReserveRequest):
    db = load_db()
    log(f"POST /reserve — {req.user_name} tentando reservar {req.seat_id}")

    session = next((s for s in db["sessions"] if s["id"] == req.session_id), None)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    seat = next((s for s in session["seats"] if s["id"] == req.seat_id), None)
    if not seat:
        raise HTTPException(status_code=404, detail="Assento não encontrado")

    # ⚠️ RACE CONDITION — este é o problema que vamos demonstrar
    # Vários usuários chegam aqui ao mesmo tempo, todos veem available=True
    # e todos passam desta verificação antes de qualquer um salvar.
    if not seat["available"]:
        log(f"  ✗ {req.user_name} — assento {req.seat_id} já estava marcado como reservado")
        raise HTTPException(status_code=409, detail="Assento já reservado")

    log(f"  ✓ {req.user_name} passou da verificação — processando pagamento...")

    # Simula latência de processamento — janela onde a race condition acontece
    time.sleep(2.0)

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

    log(f"  ★ Reserva {reservation['id']} confirmada para {req.user_name}")
    return {"message": "Reserva confirmada!", "reservation": reservation}


@app.get("/reservations", summary="Lista todas as reservas")
def get_reservations():
    db = load_db()
    total = len(db["reservations"])
    log(f"GET /reservations — {total} reservas no sistema")
    return {
        "total": total,
        "reservations": db["reservations"],
        "⚠️_nota": "Se total > 5, temos um problema de concorrência."
    }


@app.get("/log", summary="🔍 Ver log ao vivo das requisições")
def get_log():
    return {"entries": LOG[-50:]}


@app.post("/reset", summary="🔄 Reseta banco e log para nova rodada")
def reset_db():
    global LOG
    LOG = []
    save_db(default_db())
    log("Sistema resetado. Nova rodada iniciada.")
    return {"message": "Pronto. 5 assentos disponíveis. Pode atacar."}


# ---------- battle ----------

@app.get("/battle/join", summary="📱 Página de entrada na batalha", response_class=HTMLResponse)
def battle_join_page():
    return HTMLResponse("""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CineOrdem — Batalha ao Vivo</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, sans-serif;
      background: #0f0f0f; color: #fff;
      min-height: 100vh; display: flex;
      align-items: center; justify-content: center;
    }
    .card {
      background: #1a1a1a; border-radius: 16px;
      padding: 36px 28px; max-width: 420px;
      width: 90%; text-align: center;
    }
    h1 { font-size: 1.6rem; margin-bottom: 6px; }
    .subtitle { color: #888; font-size: 0.9rem; margin-bottom: 28px; line-height: 1.5; }
    input {
      width: 100%; padding: 14px 16px;
      border-radius: 10px; border: 1px solid #333;
      background: #111; color: #fff;
      font-size: 1rem; margin-bottom: 14px;
      outline: none; transition: border-color 0.2s;
    }
    input:focus { border-color: #e50914; }
    button {
      width: 100%; padding: 14px;
      border-radius: 10px; border: none;
      background: #e50914; color: #fff;
      font-size: 1rem; font-weight: 700;
      cursor: pointer; transition: opacity 0.2s;
    }
    button:disabled { background: #333; color: #666; cursor: default; }
    .status { margin-top: 20px; font-size: 0.95rem; min-height: 26px; }
    .success { color: #4caf50; font-weight: 600; }
    .error   { color: #e50914; }
    .waiting { color: #888; }
  </style>
</head>
<body>
  <div class="card">
    <h1>🎬 CineOrdem</h1>
    <p class="subtitle">
      Assento A1 · Homem-Aranha · 19:00<br>
      Todo mundo vai tentar reservar ao mesmo tempo.
    </p>
    <input id="name" type="text" placeholder="Seu nome" autofocus autocomplete="off" />
    <button id="btn" onclick="join()">Entrar na Batalha</button>
    <div class="status" id="status"></div>
  </div>
  <script>
    async function join() {
      const name = document.getElementById('name').value.trim();
      if (!name) { shake(); return; }
      const btn = document.getElementById('btn');
      const status = document.getElementById('status');
      btn.disabled = true;
      btn.textContent = 'Entrando...';
      status.className = 'status waiting';
      status.textContent = 'Aguardando...';
      try {
        const res = await fetch('/battle/join', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_name: name })
        });
        const data = await res.json();
        if (res.ok) {
          status.className = 'status success';
          status.textContent = `✅ Posição ${data.position} — aguarde o professor iniciar!`;
          btn.textContent = 'Na fila!';
        } else {
          status.className = 'status error';
          status.textContent = data.detail || 'Erro ao entrar.';
          btn.disabled = false;
          btn.textContent = 'Tentar novamente';
        }
      } catch (e) {
        status.className = 'status error';
        status.textContent = 'Erro de conexão.';
        btn.disabled = false;
        btn.textContent = 'Tentar novamente';
      }
    }
    function shake() {
      const input = document.getElementById('name');
      input.style.borderColor = '#e50914';
      setTimeout(() => input.style.borderColor = '#333', 800);
    }
    document.getElementById('name').addEventListener('keydown', e => {
      if (e.key === 'Enter') join();
    });
  </script>
</body>
</html>""")


@app.post("/battle/join", summary="📱 Entrar na batalha ao vivo")
def battle_join(req: BattleJoinRequest):
    with _battle_lock:
        if _battle["active"]:
            raise HTTPException(status_code=409, detail="Batalha em andamento, aguarde a próxima rodada.")
        _battle["waiting"].append(req.user_name)
        position = len(_battle["waiting"])
    log(f"BATTLE — {req.user_name} entrou na fila (posição {position})")
    return {
        "message": "Você está na batalha! Aguardando o professor iniciar...",
        "position": position
    }


@app.get("/battle/status", summary="👥 Ver quantos estão esperando")
def battle_status():
    return {
        "waiting": len(_battle["waiting"]),
        "players": _battle["waiting"],
        "active": _battle["active"]
    }


@app.post("/battle/start", summary="🚀 [PROFESSOR] Disparar todas as reservas ao mesmo tempo")
def battle_start():
    with _battle_lock:
        if _battle["active"]:
            raise HTTPException(status_code=409, detail="Batalha já em andamento.")
        if not _battle["waiting"]:
            raise HTTPException(status_code=400, detail="Nenhum usuário na fila.")
        players = list(_battle["waiting"])
        _battle["active"] = True
        _battle["results"] = []

    log(f"BATTLE START — {len(players)} usuários disparando ao mesmo tempo para A1")

    results = []
    results_lock = threading.Lock()

    def try_reserve(user_name: str):
        db = load_db()
        session = next((s for s in db["sessions"] if s["id"] == "sess-1"), None)
        seat = next((s for s in session["seats"] if s["id"] == "A1"), None)

        if not seat["available"]:
            log(f"  ✗ {user_name} — assento já reservado quando chegou")
            with results_lock:
                results.append({"user": user_name, "status": "rejected"})
            return

        log(f"  ✓ {user_name} passou da verificação — processando...")

        # ⚠️ janela da race condition — todos passam aqui antes de qualquer um salvar
        time.sleep(2.0)

        with _res_id_lock:
            _res_id[0] += 1
            res_num = _res_id[0]

        seat["available"] = False
        reservation = {
            "id": f"res-{res_num}",
            "user": user_name,
            "session_id": "sess-1",
            "seat_id": "A1",
            "movie": session["movie"],
            "time": session["time"]
        }
        db["reservations"].append(reservation)
        save_db(db)

        log(f"  ★ {user_name} — reserva confirmada ({reservation['id']})")
        with results_lock:
            results.append({"user": user_name, "status": "confirmed", "reservation_id": reservation["id"]})

    threads = [threading.Thread(target=try_reserve, args=(u,)) for u in players]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    confirmed = [r for r in results if r["status"] == "confirmed"]
    log(
        f"BATTLE END — {len(confirmed)} reservas confirmadas para 1 assento "
        f"{'⚠️  RACE CONDITION DETECTADA' if len(confirmed) > 1 else '✓ sem conflito'}"
    )

    with _battle_lock:
        _battle["active"] = False
        _battle["waiting"] = []
        _battle["results"] = results

    return {
        "total_players": len(players),
        "confirmed": len(confirmed),
        "race_condition_detected": len(confirmed) > 1,
        "results": results
    }


@app.get("/battle/results", summary="📊 Resultado da última batalha")
def battle_results():
    confirmed = [r for r in _battle["results"] if r["status"] == "confirmed"]
    return {
        "total_played": len(_battle["results"]),
        "confirmed": len(confirmed),
        "race_condition_detected": len(confirmed) > 1,
        "results": _battle["results"]
    }


@app.post("/battle/reset", summary="🔄 Resetar batalha e banco para nova rodada")
def battle_reset():
    global LOG
    with _battle_lock:
        _battle["waiting"] = []
        _battle["results"] = []
        _battle["active"] = False
    with _res_id_lock:
        _res_id[0] = 0
    LOG = []
    save_db(default_db())
    log("BATTLE RESET — pronto para nova rodada")
    return {"message": "Pronto para nova rodada."}

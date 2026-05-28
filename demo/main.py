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

_db_write_lock = threading.RLock()  # RLock permite reentrada na mesma thread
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

    with _res_id_lock:
        _res_id[0] += 1
        res_num = _res_id[0]

    seat["available"] = False
    reservation = {
        "id": f"res-{res_num}",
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
  <title>CineOrdem</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, sans-serif;
      background: #0f0f0f; color: #fff;
      min-height: 100vh; display: flex;
      align-items: center; justify-content: center;
    }
    .screen {
      background: #1a1a1a; border-radius: 20px;
      padding: 40px 28px; max-width: 400px;
      width: 92%; text-align: center;
      transition: opacity 0.3s;
    }
    .icon { font-size: 3rem; margin-bottom: 12px; }
    h1 { font-size: 1.5rem; margin-bottom: 6px; }
    .sub { color: #777; font-size: 0.88rem; line-height: 1.6; margin-bottom: 28px; }
    input {
      width: 100%; padding: 14px 16px;
      border-radius: 12px; border: 1.5px solid #2a2a2a;
      background: #111; color: #fff; font-size: 1rem;
      margin-bottom: 12px; outline: none;
      transition: border-color 0.2s;
    }
    input:focus { border-color: #e50914; }
    .btn {
      width: 100%; padding: 15px;
      border-radius: 12px; border: none;
      background: #e50914; color: #fff;
      font-size: 1rem; font-weight: 700;
      cursor: pointer; letter-spacing: 0.3px;
    }
    .btn:disabled { background: #2a2a2a; color: #555; cursor: default; }
    .badge {
      display: inline-block; margin-top: 20px;
      padding: 8px 18px; border-radius: 20px;
      font-size: 0.85rem; font-weight: 600;
    }
    .badge-wait   { background: #1e1e1e; color: #888; border: 1px solid #333; }
    .badge-run    { background: #1a1200; color: #f0a500; border: 1px solid #f0a500; }
    .badge-ok     { background: #0a1f0a; color: #4caf50; border: 1px solid #4caf50; }
    .badge-denied { background: #1f0a0a; color: #e50914; border: 1px solid #e50914; }
    .ticket {
      margin-top: 24px; padding: 20px;
      background: #111; border-radius: 14px;
      border: 1px solid #2a2a2a; text-align: left;
    }
    .ticket-row { display: flex; justify-content: space-between; margin-bottom: 10px; }
    .ticket-label { color: #555; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.5px; }
    .ticket-value { font-size: 0.95rem; font-weight: 600; }
    .ticket-id { color: #e50914; font-size: 1.1rem; font-weight: 700; letter-spacing: 1px; }
    .dots::after {
      content: '';
      animation: dots 1.4s infinite;
    }
    @keyframes dots {
      0%   { content: ''; }
      33%  { content: '.'; }
      66%  { content: '..'; }
      100% { content: '...'; }
    }
  </style>
</head>
<body>
  <div class="screen" id="screen">
    <div class="icon">🎬</div>
    <h1>CineOrdem</h1>
    <p class="sub">Assento A1 · Homem-Aranha · 19:00<br>Todo mundo vai tentar reservar ao mesmo tempo.</p>
    <input id="nameInput" type="text" placeholder="Seu nome" autofocus autocomplete="off" />
    <button class="btn" id="btn" onclick="join()">Entrar na Batalha</button>
  </div>

  <script>
    let myName = '';
    let myPosition = 0;
    let pollTimer = null;

    async function join() {
      const name = document.getElementById('nameInput').value.trim();
      if (!name) {
        const input = document.getElementById('nameInput');
        input.style.borderColor = '#e50914';
        setTimeout(() => input.style.borderColor = '#2a2a2a', 900);
        return;
      }
      setBtn('Entrando...', true);
      try {
        const res = await fetch('/battle/join', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_name: name })
        });
        const data = await res.json();
        if (res.ok) {
          myName = name;
          myPosition = data.position;
          showWaiting();
          startPolling();
        } else {
          setBtn('Entrar na Batalha', false);
          showBadge(data.detail || 'Erro ao entrar.', 'badge-denied');
        }
      } catch (e) {
        setBtn('Entrar na Batalha', false);
        showBadge('Erro de conexão.', 'badge-denied');
      }
    }

    function startPolling() {
      pollTimer = setInterval(async () => {
        try {
          const res = await fetch('/battle/status');
          const s = await res.json();
          if (s.active) {
            showRunning();
          } else if (s.finished) {
            clearInterval(pollTimer);
            const myResult = s.results.find(r => r.user === myName);
            showResult(myResult);
          }
        } catch (e) { /* ignora falha de rede pontual */ }
      }, 800);
    }

    function showWaiting() {
      document.getElementById('screen').innerHTML = `
        <div class="icon">🎟️</div>
        <h1>Na fila!</h1>
        <p class="sub">Posição <strong>#${myPosition}</strong><br>Aguardando o professor iniciar<span class="dots"></span></p>
        <span class="badge badge-wait">Em espera</span>
      `;
    }

    function showRunning() {
      document.getElementById('screen').innerHTML = `
        <div class="icon">⚔️</div>
        <h1>Batalha em andamento</h1>
        <p class="sub">Processando sua reserva<span class="dots"></span></p>
        <span class="badge badge-run">Em andamento</span>
      `;
    }

    function showResult(result) {
      if (!result || result.status === 'rejected') {
        document.getElementById('screen').innerHTML = `
          <div class="icon">❌</div>
          <h1>Reserva Negada</h1>
          <p class="sub">O assento A1 já estava ocupado<br>quando você chegou.</p>
          <span class="badge badge-denied">Não confirmado</span>
        `;
        return;
      }
      document.getElementById('screen').innerHTML = `
        <div class="icon">✅</div>
        <h1>Reserva Confirmada!</h1>
        <div class="ticket">
          <div class="ticket-row">
            <span class="ticket-label">ID</span>
            <span class="ticket-value ticket-id">${result.reservation_id}</span>
          </div>
          <div class="ticket-row">
            <span class="ticket-label">Nome</span>
            <span class="ticket-value">${result.user}</span>
          </div>
          <div class="ticket-row">
            <span class="ticket-label">Assento</span>
            <span class="ticket-value">${result.seat_id}</span>
          </div>
          <div class="ticket-row">
            <span class="ticket-label">Sessão</span>
            <span class="ticket-value">${result.time}</span>
          </div>
          <div class="ticket-row" style="margin-bottom:0">
            <span class="ticket-label">Filme</span>
            <span class="ticket-value" style="font-size:0.82rem;max-width:60%;text-align:right">${result.movie}</span>
          </div>
        </div>
        <span class="badge badge-ok" style="margin-top:16px">Confirmado</span>
      `;
    }

    function setBtn(text, disabled) {
      const btn = document.getElementById('btn');
      if (btn) { btn.textContent = text; btn.disabled = disabled; }
    }

    function showBadge(msg, cls) {
      let el = document.getElementById('badge');
      if (!el) {
        el = document.createElement('span');
        el.id = 'badge';
        document.getElementById('screen').appendChild(el);
      }
      el.className = 'badge ' + cls;
      el.textContent = msg;
    }

    document.getElementById('nameInput')?.addEventListener('keydown', e => {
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
    results = list(_battle["results"])
    return {
        "waiting": len(_battle["waiting"]),
        "players": _battle["waiting"],
        "active": _battle["active"],
        "finished": not _battle["active"] and len(results) > 0,
        "results": results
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
        # Leitura inicial — todos leem ao mesmo tempo e veem available=True
        db = load_db()
        session = next((s for s in db["sessions"] if s["id"] == "sess-1"), None)
        seat = next((s for s in session["seats"] if s["id"] == "A1"), None)

        if not seat["available"]:
            log(f"  ✗ {user_name} — assento já reservado quando chegou")
            with results_lock:
                results.append({"user": user_name, "status": "rejected", "seat_id": "A1"})
            return

        log(f"  ✓ {user_name} passou da verificação — processando...")

        # ⚠️ janela da race condition — todos passam aqui antes de qualquer um salvar
        time.sleep(2.0)

        with _res_id_lock:
            _res_id[0] += 1
            res_num = _res_id[0]

        reservation = {
            "id": f"res-{res_num}",
            "user": user_name,
            "session_id": "sess-1",
            "seat_id": "A1",
            "movie": session["movie"],
            "time": session["time"]
        }

        # Recarrega o banco dentro do lock para acumular todas as reservas no arquivo
        with _db_write_lock:
            current_db = load_db()
            for sess in current_db["sessions"]:
                if sess["id"] == "sess-1":
                    for s in sess["seats"]:
                        if s["id"] == "A1":
                            s["available"] = False
            current_db["reservations"].append(reservation)
            save_db(current_db)

        log(f"  ★ {user_name} — reserva confirmada ({reservation['id']})")
        with results_lock:
            results.append({
                "user": user_name,
                "status": "confirmed",
                "reservation_id": reservation["id"],
                "seat_id": "A1",
                "movie": session["movie"],
                "time": session["time"]
            })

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

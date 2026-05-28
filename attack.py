"""
ataque.py — Simulação de concorrência

Roda 10 requisições simultâneas tentando reservar o mesmo assento.
Use isso para demonstrar o problema de race condition ao vivo.

Como usar:
    python ataque.py

O que esperar:
    - Todas as 10 requisições vão "ver" o assento disponível
    - Mais de uma vai confirmar a reserva
    - Isso não deveria acontecer
"""

import threading
import urllib.request
import json

URL = "http://localhost:8000/reserve"
PAYLOAD = {
    "session_id": "sess-1",
    "seat_id": "A1",
    "user_name": ""  # preenchido abaixo por cada thread
}

results = []
lock = threading.Lock()

def tentar_reserva(usuario: str):
    body = json.dumps({**PAYLOAD, "user_name": usuario}).encode()
    req = urllib.request.Request(
        URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
            with lock:
                results.append({"user": usuario, "status": "✅ CONFIRMADO", "data": data})
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        with lock:
            results.append({"user": usuario, "status": f"❌ {e.code}", "data": body})

# Cria 10 threads — uma por "usuário"
usuarios = [f"usuario-{i+1}" for i in range(10)]
threads = [threading.Thread(target=tentar_reserva, args=(u,)) for u in usuarios]

print("🚀 Lançando 10 requisições simultâneas para o mesmo assento A1...\n")

# Dispara todas ao mesmo tempo
for t in threads:
    t.start()
for t in threads:
    t.join()

# Resultado
print("\n📊 Resultado:\n")
confirmados = 0
for r in sorted(results, key=lambda x: x["user"]):
    print(f"  {r['status']}  {r['user']}")
    if "CONFIRMADO" in r["status"]:
        confirmados += 1

print(f"\n{'='*40}")
print(f"  Reservas confirmadas: {confirmados}")
print(f"  Assentos disponíveis: 1")
if confirmados > 1:
    print(f"\n  ⚠️  RACE CONDITION detectada.")
    print(f"  {confirmados} pessoas reservaram o mesmo assento.")
    print(f"  É exatamente isso que derrubou o ingresso.com.")
else:
    print(f"\n  Nenhuma concorrência detectada nesta rodada.")
    print(f"  Tente rodar novamente ou aumentar o número de threads.")
print(f"{'='*40}\n")

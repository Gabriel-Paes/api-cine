"""
demo-persistencia.py — Prova ao vivo que os dados sobrevivem ao restart.

Como usar na aula:
    1. Suba a API: uvicorn main:app --reload
    2. Rode este script:  python demo-persistencia.py
    3. Pare a API (Ctrl+C no terminal dela)
    4. Suba a API de novo: uvicorn main:app --reload
    5. Rode este script de novo:  python demo-persistencia.py
    6. As reservas ainda estão lá.
"""

import urllib.request
import json

BASE = "http://localhost:8000"


def get(path):
    with urllib.request.urlopen(f"{BASE}{path}") as r:
        return json.loads(r.read())


def post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read()), r.status
    except urllib.error.HTTPError as e:
        return json.loads(e.read()), e.code


print("\n" + "═" * 50)
print("  DEMO — Persistência de Dados")
print("  Ordem Dev · Módulo 3")
print("═" * 50)

status = get("/status")
print(f"\n🟢 API online")
print(f"   Ambiente:    {status['environment']}")
print(f"   Reservas:    {status['total_reservations']} no banco")
print(f"   Arquivo DB:  {status['db_file']} — existe: {status['db_exists']}")

reservations = get("/reservations")
total = reservations["total"]

print(f"\n📋 Reservas encontradas: {total}")
if total > 0:
    for r in reservations["reservations"]:
        print(f"   [{r['id']}] {r['user']} → {r['seat_id']} ({r['time']})")
else:
    print("   Nenhuma reserva ainda.")
    print("\n   Fazendo uma reserva de teste...")
    body = {"session_id": "sess-1", "seat_id": "A1", "user_name": "Demo M3"}
    result, code = post("/reserve", body)
    if code == 201:
        print(f"   ✅ Reserva criada: {result['reservation']['id']}")
        print(f"\n   👉 Agora pare a API (Ctrl+C) e suba de novo.")
        print(f"      Rode este script novamente para ver os dados persistidos.")
    else:
        print(f"   ❌ Erro {code}: {result}")

print("\n" + "═" * 50 + "\n")

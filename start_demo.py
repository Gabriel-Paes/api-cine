"""
start_demo.py — Inicialização da demo com ngrok e QR code

Como usar:
    1. Adicione seu token no arquivo .env:
           NGROK_AUTH_TOKEN=seu_token_aqui
    2. Execute:
           python start_demo.py

O que acontece:
    - Sobe a API demo na porta 8000
    - Cria um túnel público via ngrok
    - Imprime o QR code para /battle/join no terminal
    - Alunos escaneiam o QR e entram na batalha pelo celular
"""

import os
import sys
import time
import threading
import subprocess
from pathlib import Path


def load_env():
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())


load_env()


def start_uvicorn():
    subprocess.run(
        [sys.executable, "-m", "uvicorn", "demo.main:app", "--host", "0.0.0.0", "--port", "8000"],
        check=True
    )


print("\n🎬  CineOrdem — Demo ao Vivo")
print("━" * 42)
print("Subindo API na porta 8000...")

server_thread = threading.Thread(target=start_uvicorn, daemon=True)
server_thread.start()
time.sleep(2)

try:
    from pyngrok import ngrok
except ImportError:
    print("❌  pyngrok não instalado. Execute: pip install -r requirements.txt")
    sys.exit(1)

try:
    import qrcode
except ImportError:
    print("❌  qrcode não instalado. Execute: pip install -r requirements.txt")
    sys.exit(1)

auth_token = os.getenv("NGROK_AUTH_TOKEN")
if auth_token:
    ngrok.set_auth_token(auth_token)
else:
    print("⚠️   NGROK_AUTH_TOKEN não encontrado — usando sessão anônima (limite de conexões)")

tunnel = ngrok.connect(8000)
public_url = tunnel.public_url
battle_url = f"{public_url}/battle/join"

qr = qrcode.QRCode(border=1)
qr.add_data(battle_url)
qr.make(fit=True)

print(f"\n✅  API online:  {public_url}")
print(f"\n📱  QR Code — aponte a câmera para entrar na batalha:\n")
qr.print_ascii(invert=True)
print(f"\n🔗  {battle_url}\n")
print("━" * 42)
print(f"📊  Status:   {public_url}/battle/status")
print(f"🚀  Iniciar:  POST {public_url}/battle/start")
print(f"📋  Docs:     {public_url}/docs")
print("━" * 42)
print("\nCtrl+C para encerrar.\n")

try:
    server_thread.join()
except KeyboardInterrupt:
    print("\nEncerrando...")
    ngrok.disconnect(public_url)
    ngrok.kill()

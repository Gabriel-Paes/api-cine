# CineOrdem API — Ordem Dev · Módulo 2

> _"Por que o site do ingresso.com caiu quando todo mundo tentou comprar o Homem-Aranha ao mesmo tempo?"_

Neste módulo vamos construir um sistema de reserva de ingressos — e descobrir, na prática, por que ele quebra quando muita gente acessa ao mesmo tempo.

---

## 🚀 Rodar agora (sem instalar nada)

[![Abrir no Codespace](https://github.com/codespaces/badge.svg)](https://codespaces.new/Gabriel-Paes/api-cine?quickstart=1)

> Clique no botão, aguarde ~60 segundos, e você terá um ambiente completo no browser.

---

## Rodar local (se preferir)

```bash
git clone https://github.com/Gabriel-Paes/api-cine
cd api-cine
pip install -r requirements.txt

# versão base (código para a aula)
uvicorn base.main:app --reload

# versão demo (usada pelo professor)
uvicorn demo.main:app --reload --port 8001
```

Acesse a documentação interativa (Swagger):
- Base: http://localhost:8000/docs
- Demo: http://localhost:8001/docs

---

## Estrutura do repositório

```
api-cine/
├── base/
│   └── main.py           ← código que você vai explorar na aula
├── demo/
│   └── main.py           ← versão do professor (com logs + /battle)
├── attack.py             ← simula 10 requisições simultâneas (porta 8000)
├── requirements.txt
├── .devcontainer/
│   └── devcontainer.json ← configuração do Codespace
└── README.md
```

---

## O que vamos fazer nessa aula

1. Subir a API e explorar as rotas no Swagger
2. Reservar um assento — funciona perfeitamente
3. Reservar o **mesmo assento** com várias pessoas ao mesmo tempo
4. Observar o que acontece — e entender por quê

Spoiler: o problema não é bug. É arquitetura.

---

## Rotas da API

| Método | Rota | O que faz |
|--------|------|-----------|
| GET | `/sessions` | Lista as sessões disponíveis |
| GET | `/sessions/{id}/seats` | Ver assentos de uma sessão |
| POST | `/reserve` | Reservar um assento |
| GET | `/reservations` | Ver todas as reservas feitas |
| DELETE | `/reservations/{id}` | Cancelar uma reserva |
| POST | `/reset` | Resetar o banco para nova rodada |

### Rotas extras na versão demo

| Método | Rota | O que faz |
|--------|------|-----------|
| GET | `/battle/join` | Página para entrar na batalha ao vivo (QR code) |
| GET | `/battle/status` | Quantos estão esperando |
| POST | `/battle/start` | **[Professor]** Dispara todas as reservas ao mesmo tempo |
| GET | `/battle/results` | Resultado da última batalha |
| POST | `/battle/reset` | Reseta batalha e banco |
| GET | `/log` | Log ao vivo das requisições |

---

## Demonstração ao vivo (`/battle`)

O endpoint `/battle` garante a race condition mesmo sem depender do timing dos cliques:

1. Professor sobe a demo e compartilha o QR code (via `start_demo.py` na branch `dev`)
2. Alunos escaneiam → caem na página `/battle/join` → digitam o nome
3. Professor bate `POST /battle/start` no Swagger
4. O servidor dispara todas as reservas **simultaneamente** em threads separadas
5. Todos passam pela verificação de disponibilidade ao mesmo tempo — e todos confirmam

> `attack.py` faz a mesma coisa via linha de comando, mas aponta para a porta 8000 (versão base).

---

## Contexto

Parte do projeto **Ordem Dev — Do Código à Produção**.  
Módulo anterior: [Módulo 1 — Versionamento com Git](#)

# ✦ Lastro

<p align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0B1B33,50:13294B,100:1F4E9A&height=230&section=header&text=Lastro&fontSize=52&fontColor=FFFFFF&animation=fadeIn&fontAlignY=35&desc=Contas%20a%20pagar%20com%20evid%C3%AAncia&descAlignY=58&descSize=18" width="100%" />

</p>

<p align="center">

<img src="https://readme-typing-svg.demolab.com?font=IBM+Plex+Mono&size=19&duration=2800&pause=700&color=7FA6E6&center=true&vCenter=true&width=920&lines=Do+documento+recebido+ao+lan%C3%A7amento+no+ERP;Nenhum+valor+entra+sem+evid%C3%AAncia;O+modelo+l%C3%AA%2C+as+regras+conferem%2C+a+pessoa+decide;Cada+campo+marcado+na+p%C3%A1gina+de+onde+saiu" alt="Lastro" />

</p>

<p align="center">

<img src="https://img.shields.io/badge/Python-3.12-1F4E9A?style=for-the-badge&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/FastAPI-API-1F4E9A?style=for-the-badge&logo=fastapi&logoColor=white" />
<img src="https://img.shields.io/badge/PostgreSQL-17-1F4E9A?style=for-the-badge&logo=postgresql&logoColor=white" />
<img src="https://img.shields.io/badge/Redis-fila-1F4E9A?style=for-the-badge&logo=redis&logoColor=white" />
<img src="https://img.shields.io/badge/Google%20Gemini-extra%C3%A7%C3%A3o-1F4E9A?style=for-the-badge&logo=google&logoColor=white" />
<img src="https://img.shields.io/badge/React-TypeScript-1F4E9A?style=for-the-badge&logo=react&logoColor=white" />
<img src="https://img.shields.io/badge/Testes-226%20pytest%20%2B%2023%20vitest-13294B?style=for-the-badge&logo=pytest&logoColor=white" />
<img src="https://img.shields.io/badge/vers%C3%A3o-0.2-13294B?style=for-the-badge" />

</p>

<p align="center">

<a href="https://github.com/carinasouzasants-dev/lastro">
<img src="https://img.shields.io/badge/GitHub-Reposit%C3%B3rio-181717?style=for-the-badge&logo=github&logoColor=white" />
</a>

<a href="https://github.com/carinasouzasants-dev/lastro/actions/workflows/ci.yml">
<img src="https://github.com/carinasouzasants-dev/lastro/actions/workflows/ci.yml/badge.svg" alt="CI" />
</a>

</p>

---

## 🔎 Visão geral

O financeiro de uma empresa recebe centenas de documentos por mês: notas fiscais de produto e de serviço, boletos e faturas. Em muitas empresas, alguém abre cada um, digita os dados no ERP, confere com o pedido de compra e pede aprovação. É lento, caro e cheio de erro de digitação.

O **Lastro** automatiza esse caminho com uma regra que não se negocia:

**nenhum valor entra no ERP sem uma evidência que alguém possa conferir.**

Lastro é o que sustenta um valor. Aqui, todo lançamento tem o documento, os campos lidos, a posição de cada campo na página, as validações e o histórico que o sustentam.

```text
Documento chega
        ↓
O modelo lê os campos
        ↓
Cada valor é procurado na página
        ↓
As regras conferem
        ↓
Tudo certo → lança sozinho      Algo errado → revisão, com o motivo
```

<p align="center">
<img src="docs/images/caixa-de-entrada.png" width="90%" alt="Caixa de entrada com notas lançadas e em revisão" />
</p>

---

## 🎯 O que o projeto faz

- Recebe NF-e em XML, DANFE e NFS-e em PDF, com texto ou **escaneados**.
- Lê PDF escaneado com OCR em português.
- Identifica o tipo do documento por regras. Só pergunta ao modelo quando as regras não decidem.
- Extrai os campos com o **Gemini**, num formato fixo, e normaliza dinheiro, datas e CNPJ.
- **Procura cada valor na página.** O que o modelo disse e não está no documento não conta como evidência.
- Marca cada campo no PDF com uma caixa. Clicar no campo mostra de onde ele saiu.
- Valida CNPJ, se a nota é para a própria empresa, fornecedor cadastrado e ativo no ERP, chave de acesso, soma dos itens, vencimento e nota repetida.
- Lança sozinho no ERP quando tudo passa. Quando não passa, manda para a revisão com o motivo escrito.
- Na revisão, a pessoa corrige o campo, as validações rodam de novo e ela aprova.
- Registra cada chamada ao modelo: finalidade, versão do prompt, tokens e tempo. O texto do documento não é gravado.
- Guarda uma auditoria que o banco não deixa alterar nem apagar.

---

# 🧭 A revisão

Este é o momento em que a IA e a pessoa trabalham juntas.

Na NFS-e escaneada abaixo, o modelo leu **R$ 2.910,00** no valor do serviço. O documento diz **R$ 2.190,00**. Como o valor lido não existe na página, o campo fica sem caixa, em âmbar, e o documento não é lançado. Documento escaneado nunca é lançado sozinho: o OCR pode errar do mesmo jeito que o modelo, então uma pessoa sempre confere.

<p align="center">
<img src="docs/images/revisao-escaneada.png" width="90%" alt="Revisão: PDF escaneado com as caixas de cada campo e o valor do serviço sem evidência" />
</p>

A pessoa corrige o valor no próprio campo (atalho `E`) e aprova. Lançar no ERP não tem volta, então aprovar sempre pede confirmação. Se o modelo inventou um campo que não existe, ela marca "não consta no documento".

<p align="center">
<img src="docs/images/corrigindo-campo.png" width="90%" alt="Corrigindo o valor do serviço" />
</p>

A correção entra no histórico com o valor antigo, o novo e quem corrigiu. Depois o documento é lançado.

<p align="center">
<img src="docs/images/lancado-com-historico.png" width="90%" alt="Documento lançado com o histórico completo" />
</p>

---

# ⚡ Como um documento anda

```text
Recebido → Lido → Classificado → Extraído → Validado → Conferido
                                                          │
                               ┌──────────────────────────┤
                               ▼                          ▼
                          Em revisão               Pronto para lançar
                       (com o motivo)                     │
                               │                          │
                   corrige e aprova                       │
                               ▼                          ▼
                           Aprovado ───────────────► Lançado

  Qualquer etapa pode ir para Falhou (com o motivo) ou Descartado (por uma pessoa).
```

A decisão de lançar sozinho **não usa confiança declarada pelo modelo**. O modelo nem devolve uma. Um documento só segue se:

1. os campos obrigatórios foram lidos;
2. cada valor lido foi achado no documento, e o valor a pagar está junto do rótulo dele;
3. na NFS-e, o valor líquido bate com o serviço menos as retenções;
4. o documento não é escaneado;
5. todas as validações que bloqueiam passaram.

---

# 🛡️ Como o modelo é usado com segurança

| Risco | O que o Lastro faz |
|---|---|
| O modelo inventa ou erra um dígito | O valor precisa ser achado na página. Sem evidência, vai para revisão |
| O modelo pega um número que existe, mas no lugar errado | O valor a pagar precisa estar junto do rótulo dele, e o líquido da NFS-e precisa fechar com o serviço menos as retenções |
| O OCR lê errado | Documento escaneado sempre passa por uma pessoa |
| O documento tenta dar ordens ao modelo | O texto vai isolado em `<documento>`, tratado como dado, e o grounding barra o valor inventado |
| A mesma nota chega em dois arquivos | A chave de acesso (NF-e) ou CNPJ + número (NFS-e) identifica a nota, e o ERP recebe a mesma chave de idempotência |
| O Gemini fica fora do ar | Até 4 tentativas com espera; depois disso, revisão com o motivo. A fila não trava |
| Não há chave configurada | O sistema continua de pé: XML segue normal e PDF vai para revisão |

---

# 🏗️ Arquitetura

Monolito modular, com processamento em fila. É como a maioria das empresas faz, roda no notebook com um comando e deixa o esforço onde importa: na IA e nas regras.

```text
 Navegador (React)
        │
        ▼
 API (FastAPI) ──── cria tarefa ───► Redis (fila)
        │                                │
        ▼                                ▼
   PostgreSQL ◄──────────────────── Worker (RQ)
                                    │    │    │
                          OCR (Tesseract) │  Gemini
                                         ▼
                                   ERP simulado (HTTP, com idempotência)
```

| Pasta | O que faz |
|---|---|
| `src/lastro/reading/` | Lê o PDF: texto e posição de cada palavra, OCR quando falta texto, imagem da página |
| `src/lastro/classification.py` | Identifica o tipo do documento |
| `src/lastro/llm/` | Única porta para o modelo: Gemini, modo demonstração e registro de cada chamada |
| `src/lastro/extraction/` | Esquemas, prompts versionados e normalização dos valores |
| `src/lastro/grounding.py` | Procura cada valor na página e devolve a caixa |
| `src/lastro/checks/` | Validações |
| `src/lastro/pipeline/` | Etapas, decisão e worker |
| `src/lastro/review.py` | Corrigir campo, revalidar e aprovar |
| `src/lastro/erp_sim/` | ERP simulado, com API própria |
| `web/` | Interface em React |
| `docs/design/` | Documento de design e telas de referência |
| `docs/plans/` | Plano de implementação de cada versão |

---

# 🧪 Testes

```bash
pytest                          # 243 testes, com Postgres de verdade e OCR
cd web && npm test              # 27 testes da interface
cd e2e && npx playwright test   # o fluxo inteiro no navegador, com o sistema rodando
```

Nenhum teste chama o Gemini: o modelo é substituído por um provedor falso. O que eles travam, entre outras coisas:

- valor com um dígito trocado pelo modelo nunca é lançado;
- documento que tenta dar ordens ao modelo não passa;
- PDF escaneado com ruído é lido e cada campo ganha sua caixa;
- a mesma nota em dois arquivos vira um lançamento só;
- o processamento rodando duas vezes, ou caindo no meio, não duplica nada;
- a correção fica na auditoria com antes, depois e autor;
- aprovar é recusado quando sobra um bloqueio, como nota para outra empresa.

O GitHub Actions roda tudo a cada push, inclusive dois testes de ponta a ponta com o `docker compose`.

---

# 🚀 Como executar

## 1. Subir

Precisa de Docker.

```bash
git clone https://github.com/carinasouzasants-dev/lastro.git
cd lastro
docker compose up --build
```

Abra http://localhost:8000 e entre com:

| Pessoa | E-mail | Senha |
|---|---|---|
| Analista | marina@lastro.dev | demo1234 |
| Aprovador | paulo@lastro.dev | demo1234 |
| Admin | admin@lastro.dev | demo1234 |

Em `examples/` há documentos para testar: NF-e em XML, uma NFS-e, um DANFE e uma NFS-e escaneada. Todas as empresas e CNPJs são fictícios, com dígito verificador válido.

## 2. Ligar o Gemini

Sem chave, o Lastro roda em **modo demonstração**: o modelo é substituído por respostas gravadas em `examples/gabarito.json`. Uma delas tem um dígito trocado de propósito, para mostrar a revisão. O modo demonstração não mede nada.

Para usar o Gemini de verdade, crie um `.env` na raiz:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=SUA_CHAVE_DO_GEMINI
GEMINI_MODEL=gemini-3.5-flash-lite
```

O `.env` está no `.gitignore` e não vai para o GitHub.

## 3. Sem Docker, para desenvolver

Com Postgres, Redis e Tesseract (`tesseract-ocr-por`) na máquina:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head && python -m lastro.seed

uvicorn lastro.api.main:create_app --factory --reload      # terminal 1
rq worker documentos --with-scheduler                      # terminal 2
cd web && npm ci && npm run dev                            # terminal 3, em http://localhost:5173
```

---

# 🛠️ Tecnologias

<p align="center">

<img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
<img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white" />
<img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
<img src="https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white" />
<img src="https://img.shields.io/badge/Google%20Gemini-4285F4?style=flat-square&logo=google&logoColor=white" />
<img src="https://img.shields.io/badge/Tesseract-OCR-1F4E9A?style=flat-square" />
<img src="https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB" />
<img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" />
<img src="https://img.shields.io/badge/Tailwind-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" />
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" />
<img src="https://img.shields.io/badge/Playwright-2EAD33?style=flat-square&logo=playwright&logoColor=white" />

</p>

| Tecnologia | Papel |
|---|---|
| **Python + FastAPI** | API e regras |
| **PostgreSQL + SQLAlchemy + Alembic** | Dados e migrações, com a auditoria travada no banco |
| **Redis + RQ** | Fila e worker, com novas tentativas |
| **pdfplumber + pypdfium2** | Texto, posição das palavras e imagem da página |
| **Tesseract** | OCR em português para documentos escaneados |
| **Google Gemini** | Extração dos campos, com saída num esquema fixo |
| **React + TypeScript + Tailwind** | Interface |
| **pytest, Vitest e Playwright** | Testes de regra, de interface e de ponta a ponta |
| **Docker Compose + GitHub Actions** | Subir tudo com um comando e testar a cada push |

---

# 🗺️ Próximas versões

| Versão | O que entra |
|---|---|
| ✅ 0.1 | Esqueleto ponta a ponta com NF-e em XML |
| ✅ 0.2 | PDF e OCR, extração pelo Gemini, cada campo marcado na página, revisão com correção e aprovação |
| 0.3 | Boleto e fatura, impostos e retenções, nota provavelmente duplicada |
| 0.4 | Avaliação com gabarito no CI: acerto por campo e aprovação automática errada |
| 0.5 | Conferência com pedido de compra e recebimento, agente de exceções |
| 0.6 | Alçadas e aprovações, pasta monitorada e caixa de e-mail |
| 0.7 | Painel e custo de cada chamada ao modelo |
| 1.0 | Entrega completa, com demo publicada |

O design completo está em [`docs/design/2026-12-15-design.md`](docs/design/2026-12-15-design.md).

---

# 🔐 Limites desta versão

- A qualidade real do Gemini ainda não foi medida. Isso entra na 0.4, com um gabarito.
- Boleto e fatura são reconhecidos, mas ainda vão para revisão.
- Ainda não há conferência com pedido de compra. Um valor escrito errado pelo próprio fornecedor no documento passa no grounding; quem pega esse caso é a conferência (0.5) e a alçada (0.6).
- O ERP é simulado. O sistema não paga nada: ele lança a conta a pagar.
- Uma empresa por instalação.

---

# 👩🏻‍💻 Sobre

## Carina de Souza Santana

Estudante de Engenharia de Software na FIAP, no caminho para engenharia de IA. O Lastro é o meu projeto de aplicação: um problema real de empresa, com IA onde ela resolve e regras onde elas bastam.

---

# 🔗 Contato

<p align="center">

<a href="https://www.linkedin.com/in/carina-souza-dev">
<img src="https://img.shields.io/badge/LinkedIn-13294B?style=for-the-badge&logo=linkedin&logoColor=white" />
</a>

<a href="https://github.com/carinasouzasants-dev">
<img src="https://img.shields.io/badge/GitHub-13294B?style=for-the-badge&logo=github&logoColor=white" />
</a>

</p>

<p align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:1F4E9A,50:13294B,100:0B1B33&height=120&section=footer" width="100%" />

</p>

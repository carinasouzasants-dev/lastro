# Lastro

**Contas a pagar com evidência: do documento recebido ao lançamento no ERP, sem digitação e sem lançar nada que não dê para conferir.**

<p>
<img src="https://img.shields.io/badge/Python-3.12-1F4E9A?style=flat-square&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/FastAPI-API-1F4E9A?style=flat-square&logo=fastapi&logoColor=white" />
<img src="https://img.shields.io/badge/PostgreSQL-17-1F4E9A?style=flat-square&logo=postgresql&logoColor=white" />
<img src="https://img.shields.io/badge/Redis-fila-1F4E9A?style=flat-square&logo=redis&logoColor=white" />
<img src="https://img.shields.io/badge/React-TypeScript-1F4E9A?style=flat-square&logo=react&logoColor=white" />
<img src="https://img.shields.io/badge/vers%C3%A3o-0.1-13294B?style=flat-square" />
</p>

---

## 🔎 O problema

O financeiro de uma empresa recebe centenas de documentos por mês: notas fiscais de produto e de serviço, boletos e faturas. Em muitas empresas, alguém abre cada um, digita os dados no ERP, confere com o pedido de compra e pede aprovação. É lento, caro e cheio de erro de digitação.

O Lastro automatiza esse caminho com uma regra que não se negocia:

**nenhum valor entra no ERP sem uma evidência que alguém possa conferir.**

Lastro é o que sustenta um valor. Aqui, todo lançamento tem o documento, os campos lidos, as validações e o histórico que o sustentam.

---

## ✅ O que a versão 0.1 faz

A 0.1 é o esqueleto de ponta a ponta: o caminho inteiro funciona, para um tipo de documento.

- Login com papéis (analista, aprovador e admin).
- Envio de vários arquivos de uma vez. O tipo é conferido pelo conteúdo, não pela extensão.
- O mesmo arquivo enviado de novo não vira outro documento.
- Cada documento é processado em segundo plano, numa fila, passo a passo.
- **NF-e em XML** é lida direto do XML, sem modelo de IA. Quando há XML, ler com IA seria desperdício.
- Validações: CNPJ do emitente e do destinatário, nota endereçada à própria empresa, fornecedor cadastrado e ativo no ERP, dígito e coerência da chave de acesso, soma dos itens e vencimento.
- Nota que passa em tudo é lançada sozinha no ERP. Nota com problema vai para revisão com o motivo escrito.
- O lançamento no ERP é idempotente: se o processamento rodar duas vezes, ou cair no meio, o ERP continua com um lançamento só.
- Histórico de cada documento, numa auditoria que o banco não deixa alterar nem apagar.

<p align="center">
<img src="docs/images/caixa-de-entrada.png" width="90%" alt="Caixa de entrada com uma nota lançada e duas em revisão" />
</p>

---

## 🧭 Como um documento anda

```text
Recebido → Lido → Classificado → Extraído → Validado → Conferido
                                                          │
                               ┌──────────────────────────┤
                               ▼                          ▼
                          Em revisão               Pronto para lançar
                       (com o motivo)                     │
                                                          ▼
                                                       Lançado

  Qualquer etapa pode ir para Falhou (com o motivo) ou Descartado (por uma pessoa).
```

A decisão de lançar sozinho **não usa confiança declarada por modelo**. Um documento só segue se todas as validações que bloqueiam passarem.

<p align="center">
<img src="docs/images/documento-em-revisao.png" width="90%" alt="Documento em revisão: a nota é para outra empresa" />
</p>

<p align="center">
<img src="docs/images/documento-lancado.png" width="90%" alt="Documento lançado com campos, validações e histórico" />
</p>

---

## 🏗️ Arquitetura

Monolito modular, com processamento em fila. É como a maioria das empresas faz, roda no notebook com um comando e deixa o esforço onde importa: nas regras e, nas próximas versões, na IA.

```text
 Navegador (React)
        │
        ▼
 API (FastAPI) ──── cria tarefa ───► Redis (fila)
        │                                │
        ▼                                ▼
   PostgreSQL ◄──────────────────── Worker (RQ)
                                         │
                                         ▼  HTTP, com chave de idempotência
                                   ERP simulado
```

| Pasta | O que faz |
|---|---|
| `src/lastro/ingestion.py` | Confere o tipo pelo conteúdo, calcula o hash, acha duplicata, guarda o original |
| `src/lastro/states.py` | Estados do documento e transições permitidas |
| `src/lastro/audit.py` | Registro de cada passo |
| `src/lastro/nfe/` | Leitura do XML da NF-e, com proteção contra XML malicioso |
| `src/lastro/checks/` | CNPJ, chave de acesso e validações da nota |
| `src/lastro/pipeline/` | Etapas, decisão e worker |
| `src/lastro/erp_sim/` | ERP simulado: fornecedores e lançamentos, com API própria |
| `src/lastro/auth/` | Login, sessão e papéis |
| `web/` | Interface em React |
| `docs/design/` | Documento de design e telas de referência |
| `docs/plans/` | Plano de implementação de cada versão |

O ERP simulado roda no mesmo processo por praticidade, mas o resto do sistema só fala com ele por HTTP, como falaria com um ERP de verdade.

---

## 🚀 Como rodar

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

Em `examples/` há três NF-e para testar: uma que é lançada sozinha, uma endereçada a outra empresa e uma de fornecedor sem cadastro. Todas as empresas e CNPJs são fictícios, com dígito verificador válido.

### Sem Docker, para desenvolver

Com Postgres e Redis rodando na máquina:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head && python -m lastro.seed

uvicorn lastro.api.main:create_app --factory --reload            # terminal 1
rq worker documentos --with-scheduler                            # terminal 2
cd web && npm ci && npm run dev                                  # terminal 3, em http://localhost:5173
```

---

## 🧪 Testes

```bash
pytest                      # 130 testes, com Postgres de verdade
cd web && npm test          # 17 testes da interface
cd e2e && npx playwright test   # o fluxo inteiro no navegador, com o sistema rodando
```

O que eles travam, entre outras coisas:

- o mesmo arquivo enviado duas vezes vira um documento só;
- o processamento rodando duas vezes, ou caindo entre o ERP e o banco, gera um lançamento só;
- XML com entidade externa ou "bomba" de expansão falha com motivo, sem derrubar o worker;
- arquivo com extensão enganosa é tratado pelo que é;
- nota para outra empresa ou de fornecedor sem cadastro nunca é lançada;
- a auditoria não aceita `UPDATE` nem `DELETE`, nem direto no banco.

O GitHub Actions roda tudo a cada push, inclusive o teste de ponta a ponta com o `docker compose`.

---

## 🗺️ Próximas versões

| Versão | O que entra |
|---|---|
| ✅ 0.1 | Esqueleto ponta a ponta com NF-e em XML |
| 0.2 | Leitura de PDF e OCR, extração com modelo, campos marcados na página |
| 0.3 | Boleto e fatura, todas as validações, duplicata provável |
| 0.4 | Avaliação com gabarito no CI: acerto por campo e aprovação automática errada |
| 0.5 | Conferência com pedido de compra e recebimento, agente de exceções |
| 0.6 | Alçadas e aprovações, pasta monitorada e caixa de e-mail |
| 0.7 | Painel e registro de custo de cada chamada ao modelo |
| 1.0 | Entrega completa, com demo publicada |

O design completo está em [`docs/design/2026-12-15-design.md`](docs/design/2026-12-15-design.md).

---

## 🔐 Limites desta versão

- Só NF-e em XML é lida. PDF é aceito e vai para revisão com o aviso de que a leitura chega na 0.2.
- Ainda não há conferência com pedido de compra; a etapa existe e passa direto.
- O ERP é simulado. O sistema não paga nada: ele lança a conta a pagar.
- Uma empresa por instalação.

---

## 👩🏻‍💻 Sobre

Projeto de **Carina de Souza Santana**, estudante de Engenharia de Software na FIAP, no caminho para engenharia de IA.

[LinkedIn](https://www.linkedin.com/in/carina-souza-dev) · [GitHub](https://github.com/carinasouzasants-dev)

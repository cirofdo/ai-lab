# notes-keeper

Ferramenta para registrar notas rápidas — descobertas, ideias, to-dos, filmes, receitas —
sem perder nada. Salva em arquivos Markdown locais.

## Arquitetura

Um módulo com a lógica, exposto como servidor MCP, com uma skill fina por cima.

- **Módulo (`core.py`)**: a lógica. Anexa a nota ao arquivo do tema, cria o arquivo se não existir.
- **Adaptador MCP (`mcp_server.py`)**: expõe as funções do core como ferramentas MCP.
- **Skill (`skills/notes-keeper/`)**: diz ao agente quando usar a ferramenta e como preparar o conteúdo.

Sem agente próprio por enquanto. Sem git: os dados são arquivos locais.

### Onde fica cada peça

| Peça | Onde fica | O que é |
|---|---|---|
| Módulo, adaptador MCP e skill | `ai-lab/notes_keeper/` | O código (produto) |
| Notas | `~/notes/notes-keeper/` | Os dados (subpasta do vault do Obsidian) |
| Registro do MCP | `~/.config/opencode/opencode.json` | A configuração da máquina |
| Segredos e configuração local | `ai-lab/.env` | Fora do git |

O caminho dos dados vem da variável de ambiente `NOTES_KEEPER_DIR`
(padrão: `./notes-keeper-data` para desenvolvimento local).

## Dados

```
~/notes/                 # vault do Obsidian
└── notes-keeper/        # dados do bot
    ├── inbox.md         # notas sem tema
    ├── churn.md         # criado na primeira nota do tema
    ├── filmes.md        # criado quando precisar
    └── README.md
```

O Obsidian não tem banco próprio: ele abre `~/notes` como vault e lê os
`.md`. O bot só precisa da pasta; o app é opcional.

- **Um arquivo por tema**, criado sob demanda.
- **Temas são dinâmicos**: não existe lista fixa. O nome vira slug
  (`"To Dos"` → `to-dos`, `"Métricas"` → `metricas`).
- **`inbox.md`** recebe notas sem tema definido.

## Formato de cada nota

Cada nota é um bullet com data, anexado ao fim do arquivo do tema:

```markdown
# Churn

- 2026-11-05 — Churn subiu 2pp depois do release 3.4; avisar a Maria antes de sexta.
- 2026-11-05 — Ideia: adicionar pesquisa de cancelamento.
```

- Data no formato `YYYY-MM-DD`.
- Conteúdo em uma linha; várias linhas são indentadas sob o bullet.
- Para to-dos, o conteúdo pode começar com `[ ]` ou `[x]`.
- Notas mais novas ficam no fim (ordem cronológica).

## Como funciona

- **Acionamento**: só por pedido explícito ("anota isso", "registra essa ideia").
- **Processamento**: o agente que chama a ferramenta monta o texto da nota,
  porque ele tem o contexto da conversa. A ferramenta só anexa e devolve o caminho.
- **Tema**: o agente identifica o tema; se não estiver claro, pergunta. Sem tema → `inbox`.
- **Sem commit, sem push**: os dados são arquivos locais.

## Clientes

- **OpenCode**: usa a skill + MCP.
- **Bot do Telegram**: `notes_keeper/telegram_bot.py`, conversa livre com LLM + MCP.
- **Depois**: Claude Code, Slack, e-mail — todos chamando a mesma lógica.

## API do core

```python
append_note(topic, content, date_str=None, data_dir=None) -> Path
list_topics(data_dir=None) -> list[str]
read_topic(topic, data_dir=None) -> str
search_notes(query, data_dir=None, limit=20) -> list[dict[str, str]]
```

## Passos

- [x] 1. Configurar o OpenCode com o OpenRouter.
- [x] 2. Criar o `dev-setup` com o AGENTS.md e o `opencode.json`.
- [x] 3. Criar a pasta de dados com `inbox.md` e um README.
- [x] 4. Criar o módulo `notes_keeper` com `append_note` e `list_topics`.
- [x] 5. Instalar o pytest e rodar a suíte de testes. (11 testes)
- [x] 6. Criar o `mcp_server.py` e testar via stdio. (Inspector opcional)
- [x] 7. Registrar o servidor no `opencode.json` global e escrever a skill.
- [ ] 8. Usar por uma semana antes de mudar qualquer coisa. (em andamento desde 2026-11-06)

**Pronto quando**: em qualquer pasta, digo "anota isso" no OpenCode e a nota aparece
no arquivo do tema certo, no formato certo.

## Fase 2

### Caminho escolhido

1. **Bot do Telegram (2a)** — conversa livre com LLM + MCP, só escrita.
2. **Leitura e busca (2b)** — depois do 2a funcionar.
3. **Backup** — repo privado no GitHub.
4. **ThinkPad** — migrar bot e notas, rodar com systemd.

### Decisões

- O bot é um host MCP: o LLM escolhe a tool; o bot executa.
- Contexto curto por chat: manter as últimas ~8 mensagens.
- Rodar local primeiro; ThinkPad depois.
- Começar com OpenRouter, mas com desenho agnóstico de provedor.

### Guardrails

Camadas já ativas, sem mudar o caminho feliz:

| Guardrail | Onde | Comportamento |
|-----------|------|---------------|
| Allowlist | bot | só responde aos IDs em `TELEGRAM_ALLOWED_USER_IDS` |
| Limite de entrada | bot | 2000 caracteres por mensagem |
| Rate limit | bot | `RATE_LIMIT_PER_MINUTE` (padrão 20) por usuário, janela de 60s |
| Timeout | agent | `LLM_TIMEOUT_SECONDS` (padrão 30) por chamada |
| Retry | agent | `LLM_MAX_RETRIES` (padrão 2) só para timeout, conexão, 429 e 5xx |
| Dedupe | agent | tool call idêntica no mesmo turno roda uma vez |

Falhas de rede esgotadas viram uma resposta amigável ao usuário, não um erro genérico.

### Backlog

- [x] Protótipo sem Telegram: mensagem → LLM com tools do MCP → tool call.
- [x] Bot 2a: Telegram + LLM + MCP, allowlist e confirmação.
- [x] Contexto por chat (~8 mensagens).
- [x] 2b: `search_notes` / `read_topic`.
- [x] Guardrails essenciais: timeout + retry no LLM, dedupe de tool call, rate limit por usuário.
- [ ] Guardrails restantes: validação de tamanho de nota/tópico, circuit breaker, tool allowlist.
- [ ] Fallback de modelos.
- [ ] Modelo local via Ollama (mesma interface OpenAI).
- [ ] Backup agendado para repo privado.
- [ ] Migrar para ThinkPad + systemd.

A validação de uma semana continua em paralelo e informa a ordem.

## Feature ideas

Ideias soltas, sem compromisso de implementação. Adicione um bullet por ideia.

- **Notas elaboradas com planejamento** — além da linha simples, permitir salvar
  uma ideia maior (objetivo, contexto, próximos passos, dúvidas) com o LLM
  organizando o texto antes de gravar. Seria um meio-termo entre a V1 atual e o
  desenho inicial que simplificamos: mais estrutura que um bullet, menos
  burocracia que tipos, tags e índice.
  - Perguntas em aberto: o core ganha um modo `planned`, ou o agente monta o
    Markdown e o core só anexa? Uma nota elaborada vira uma seção no arquivo do
    tema ou um arquivo próprio?
  - Cuidado: não reintroduzir `note_type`, tags e índice sem necessidade.

## Convenções de código

- **Todo código em inglês**: nomes de variáveis, funções, classes, comentários, docstrings,
  mensagens de erro, logs.
- Documentação (README, docs) pode ficar em português.
- Formatação e lint com `ruff`:

```bash
uv run ruff check notes_keeper tests
uv run ruff format notes_keeper tests
uv run pytest -q
```

O diagrama da arquitetura fica em [`docs/architecture.html`](../docs/architecture.html).

## Rodando o protótipo CLI

O protótipo valida o loop sem Telegram: mensagem → LLM com as tools do MCP →
tool call → arquivo.

```bash
cd ~/repos/ai-lab
cp .env.example .env   # na primeira vez
uv run python -m notes_keeper.cli
```

Para testar sem sujar o vault, use `--test`: as notas vão para
`~/notes-keeper-test` (fora do Obsidian) em vez da pasta real. O caminho pode ser
trocado com `NOTES_KEEPER_TEST_DIR`.

```bash
uv run python -m notes_keeper.cli --test
```

O `.env` define provedor, modelo, chave e pasta de notas:

```bash
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-...
LLM_MODEL=nvidia/nemotron-3.5-lightning:free
NOTES_KEEPER_DIR=~/notes/notes-keeper
```

Modelos grátis têm limite de uso e podem falhar. O DeepSeek
(`deepseek/deepseek-v4.1-flash`) é a alternativa paga, com melhor qualidade e
custo de centavos por nota.

Trocar para Ollama é só mudar `LLM_BASE_URL` para
`http://localhost:11434/v1` e o modelo.

## Rodando o bot do Telegram

1. No Telegram, fale com o `@BotFather`, mande `/newbot` e guarde o token.
2. Descubra seu ID numérico com o `@userinfobot` (ou rode o bot e mande `/id`).
3. Preencha o `.env`:

```bash
TELEGRAM_BOT_TOKEN=123456:abc...
TELEGRAM_ALLOWED_USER_IDS=123456789
```

4. Rode:

```bash
cd ~/repos/ai-lab
uv run python -m notes_keeper.telegram_bot
```

Comandos: `/start`, `/help`, `/topics`, `/clear`, `/id`.

O bot só responde aos IDs da allowlist. Sem `TELEGRAM_ALLOWED_USER_IDS`, ele
recusa todo mundo — use `/id` para descobrir o seu.

# notes-keeper

Ferramenta para registrar descobertas, ideias novas e conversas paralelas, sem perder nada.
Começa salvando em arquivos Markdown num repo git. Depois ganha integrações (Drive, Docs,
Slack, e-mail...).

## Arquitetura

Um módulo com a lógica, exposto como servidor MCP, mais uma skill fina por cima.
Sem agente próprio por enquanto.

- **Módulo (`core.py`)**: a lógica. Salva a nota, normaliza o tema, atualiza o índice, faz o commit.
- **Adaptador MCP (`mcp_server.py`)**: só expõe as funções do core como ferramentas MCP.
- **Skill (no `dev-setup`)**: diz ao agente quando usar a ferramenta e como preparar o conteúdo.
- **Agente próprio**: fica para depois, quando entrarem canais sem agente do outro lado.

### Onde fica cada peça

| Peça | Onde fica | O que é |
|---|---|---|
| Módulo e adaptador MCP | `ai-lab/notes_keeper/` | O código (produto) |
| Notas | `~/repos/notes_keeper_data/` | Os dados (repo git local separado) |
| Skill e registro do MCP | `dev-setup` | A configuração do assistente |

```
ai-lab/
└── notes_keeper/
    ├── README.md
    ├── core.py
    └── mcp_server.py

~/repos/notes_keeper_data/   (repo git local)
├── inbox/
├── <tema>/
├── INDICE.md
└── README.md
```

O caminho dos dados vem da variável de ambiente `NOTES_KEEPER_DIR` (padrão: `./notes-keeper-data` para desenvolvimento local).

## Conteúdo de cada nota

- **Versão crua e versão trabalhada, no mesmo arquivo**: a trabalhada em cima, a crua embaixo.
  A crua é a fonte da verdade; a trabalhada pode ser regerada depois.
- **Um arquivo por nota**, com data no nome (ex.: `2026-11-05-ideia-bot-notas.md`).
- **Cabeçalho**: data, tema, tipo e tags.
- **Seções da versão trabalhada**: decisões, descobertas, perguntas em aberto e próximos passos.
  Seções vazias são omitidas.

## Temas

- Toda nota pertence a um tema, com uma pasta por tema.
- Os temas são dinâmicos: a ferramenta lê os que já existem e cria novos quando necessário.
- O código normaliza os nomes (slug), então "Churn" e "churn" viram o mesmo tema.
- Tags cobrem o que cruza temas.
- Se o tema não estiver claro, o agente pergunta. A pasta `inbox/` recebe o que ainda não tem tema.

## Como funciona

- **Acionamento**: só por pedido explícito ("anota isso", "registra essa conversa").
- **Processamento (caminho A)**: o agente que chama a ferramenta monta a versão trabalhada,
  porque ele tem o contexto da conversa. A ferramenta só guarda e devolve uma confirmação
  (ex.: o caminho do arquivo salvo).
- **Commit** depois da aprovação do usuário. O `push` fica manual.
- **Conversas de fora** (ex.: chats): cola na `inbox/` e pede para processar.

## Clientes

- **Agora**: OpenCode, depois Claude Code.
- **Depois**: bot do Telegram, cujo agente chama a mesma ferramenta.
- **Mais para frente**: Slack, e-mail e outros canais sem agente. Aí entra o caminho B:
  a própria ferramenta processa, com uma função separada como `processar_inbox`.

## Passos

- [x] 1. Configurar o OpenCode com o OpenRouter.
- [x] 2. Criar o `dev-setup` com o AGENTS.md e o `opencode.json`.
- [ ] 3. Criar a pasta `notes-keeper-data/` com `inbox/` e um README.
- [ ] 4. Criar o módulo `notes-keeper` no ai-lab, começando só pela função `salvar_nota`, e testar
       pelo MCP Inspector. Depois, uma de cada vez: `listar_temas`, o índice, o commit no git.
- [ ] 5. Registrar o servidor no `opencode.json` global e escrever a skill no `dev-setup`.
- [ ] 6. Usar por uma semana antes de mudar qualquer coisa.

**Pronto quando**: em qualquer pasta, digo "anota isso" no OpenCode e aparece uma nota no
`notes-keeper-data`, no tema certo, no formato certo, com o índice atualizado e o commit feito depois da
minha aprovação.

## Rodando

```bash
# servidor MCP (a partir da raiz do ai-lab)
uv run python -m notes_keeper.mcp_server

# testar no MCP Inspector (usa o repo de dados separado)
NOTES_KEEPER_DIR=~/repos/notes_keeper_data npx @modelcontextprotocol/inspector uv run python -m notes_keeper.mcp_server
```
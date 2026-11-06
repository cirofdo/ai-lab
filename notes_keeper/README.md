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
| Notas | `~/repos/notes_keeper_data/` | Os dados (arquivos Markdown locais) |
| Registro do MCP | `~/.config/opencode/opencode.json` | A configuração da máquina |

O caminho dos dados vem da variável de ambiente `NOTES_KEEPER_DIR`
(padrão: `./notes-keeper-data` para desenvolvimento local).

## Dados

```
~/repos/notes_keeper_data/
├── inbox.md        # notas sem tema
├── churn.md        # criado na primeira nota do tema
├── movies.md       # criado quando precisar
└── README.md
```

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

- **Agora**: OpenCode.
- **Depois**: Claude Code.
- **Mais para frente**: bot do Telegram, Slack, e-mail — todos chamando a mesma lógica.

## API do core

```python
append_note(topic, content, date_str=None, data_dir=None) -> Path
list_topics(data_dir=None) -> list[str]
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

## Fase 2 (a decidir)

Candidatos, em ordem sugerida:

1. **Validar por uma semana** — usar de verdade e anotar os atritos. (em andamento)
2. **Bot do Telegram (nível 1)** — comandos, sem LLM, rodando local.
3. **Compartilhar** — pacote instalável e, se fizer sentido, repo próprio.
4. **Ler e buscar notas** — `/topics`, busca por texto. Só se a validação pedir.

A ordem não é obrigatória. A validação vem primeiro porque informa o resto.

## Convenções de código

- **Todo código em inglês**: nomes de variáveis, funções, classes, comentários, docstrings,
  mensagens de erro, logs.
- Documentação (README, docs) pode ficar em português.

## Rodando

```bash
# ainda não há servidor MCP; use o core diretamente
NOTES_KEEPER_DIR=~/repos/notes_keeper_data uv run python -c "
from notes_keeper.core import append_note
print(append_note('churn', 'nota de teste'))
"
```

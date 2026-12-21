# convencoes-claude

Fonte única das convenções de engenharia dos pipelines de dados — ANP, BCB, B3,
SEC, Yahoo. O arquivo que importa é **[`CONVENCOES-COMUNS.md`](CONVENCOES-COMUNS.md)**.
Os outros três existem só para levá-lo aos demais repositórios sem ninguém
copiar e colar nada.

## Como funciona

Cada repositório de destino tem um workflow chamado **Sincronizar convenções**.
Ele traz este repositório para `.convencoes/`, compara byte a byte com a cópia
local e, se diferirem, abre um pull request. Rodar é um clique: aba **Actions**
→ *Sincronizar convenções* → **Run workflow**. Fora isso roda sozinho toda
segunda-feira às 05h17 BRT, então o normal são zero cliques.

O destino carrega as regras com uma linha `@CONVENCOES-COMUNS.md` no próprio
`CLAUDE.md`. É import de arquivo local, no mesmo repositório: o Claude Code
expande sem diálogo de aprovação, ao contrário de um import que apontasse para
fora da pasta de trabalho.

```
convencoes-claude/CONVENCOES-COMUNS.md   ← você edita aqui
        │  actions/checkout
        ▼
repo-destino/.convencoes/…               ← cópia efêmera, dentro do runner
        │  sincronizar.py (compara, escreve se mudou)
        ▼
repo-destino/CONVENCOES-COMUNS.md        ← commitado, via PR
        ▲
        └── repo-destino/CLAUDE.md contém a linha @CONVENCOES-COMUNS.md
```

## Arquivos

| arquivo | papel |
|---|---|
| `CONVENCOES-COMUNS.md` | as regras. A única coisa que você edita no dia a dia |
| `sincronizar.py` | compara e escreve. Idempotente, atômico, sem rede |
| `abrir_pr.sh` | publica o ramo e abre o PR; degrada para um link se não puder |
| `workflow/sincronizar-convencoes.yml` | o que colar em `.github/workflows/` do destino |
| `tests/` | 11 testes, nenhum toca a rede |

## Pôr um repositório novo no esquema

1. O repositório precisa ter um `CLAUDE.md`. Sem ele a rotina falha de
   propósito: repositório sem instruções próprias não é destino válido.
2. Copie `workflow/sincronizar-convencoes.yml` para
   `.github/workflows/sincronizar-convencoes.yml`. Pelo editor web — o token do
   GitHub App devolve 403 em qualquer caminho sob `.github/workflows/`.
3. Actions → Sincronizar convenções → Run workflow. O primeiro PR traz a cópia
   e acrescenta a linha de import ao `CLAUDE.md`.

## O que quebra, e como se comporta quando quebra

- **Fonte truncada, vazia ou virada HTML** → para na hora, código 1, nada é
  escrito. É 4xx disfarçado, não lentidão: não adianta esperar.
- **Destino sem `CLAUDE.md`** → mesma coisa.
- **Nada mudou** → código 0, nenhum commit, nenhum PR. Rodada semanal sem
  novidade não pode gerar ruído; alarme que toca sempre ensina a ignorá-lo.
- **O repositório não deixa o `GITHUB_TOKEN` abrir PR** (Settings → Actions →
  General → Workflow permissions) → o ramo é publicado assim mesmo e o resumo
  da execução traz o link de um clique para abrir o PR à mão.
- **Cron suspenso por inatividade**: o GitHub desliga `schedule` em repositório
  sem commit por 60 dias. O clique manual continua valendo.
- **O PR de sincronização não dispara CI.** Commit empurrado com o
  `GITHUB_TOKEN` não aciona workflow — é como o GitHub evita laço infinito. O
  PR muda só markdown, então a perda é pequena, mas a regra de "PR com CI
  verde" não vale para ele, e o corpo do PR diz isso. Quem quiser CI aqui
  precisa de um PAT, com o custo que a escolha original rejeitou.

## O que este desenho não resolve

A cópia é duplicação de verdade: o arquivo existe N+1 vezes. Import entre
repositórios não existe no Claude Code, então a escolha real é entre duplicar
com um robô conferindo, ou duplicar com gente esquecendo. O PR é o ponto de
controle — ele mostra o diff antes de qualquer coisa entrar.

## CI

Desde 21/12/2026 existe `ci.yml`, em `push` na `main` e em **todo pull request**:
`python -m pytest tests -q`, `python -m py_compile sincronizar.py` e `bash -n abrir_pr.sh`.

Este é, dos onze repositórios, o que mais precisava de gate — e era o único sem nenhum.
O `sincronizar.py` daqui não publica um painel: ele **reescreve o `CLAUDE.md` de onze
repositórios**, por PR automático. Defeito aqui não quebra um dashboard, propaga markdown
errado para a frota inteira, e o revisor de cada PR vê só o diff final, não a lógica que o
gerou. Até então a proteção era disciplina: este mesmo README pedia `pytest` antes de mexer
no script. Pedido escrito não é gate.

Os dois passos além do pytest existem porque o alvo não é este repositório: `sincronizar.py`
é chamado **como script** pelos outros onze, e `abrir_pr.sh` roda no runner deles. Erro de
sintaxe em qualquer um dos dois apareceria só na segunda-feira seguinte, dentro de outro
repositório. `pip install` se limita ao pytest: o script e os testes usam apenas a biblioteca
padrão, e instalar dependência inexistente seria inventar falha de rede num gate que não
depende de rede.

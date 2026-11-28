#!/usr/bin/env bash
# Publica a sincronizacao como pull request. Nunca commita direto na main:
# a regra do conjunto e que mudanca entra por PR com CI verde, e um robo nao
# e excecao a ela.
#
# Se o repositorio nao permitir que o GITHUB_TOKEN abra PR (Settings > Actions
# > General > "Allow GitHub Actions to create and approve pull requests"), o
# ramo mesmo assim fica publicado e o resumo da execucao traz o link de um
# clique para abrir o PR a mao. Degrada e avisa; nao falha calado.
set -euo pipefail

RAMO="convencoes/sincronizar"
BASE="${BASE:-main}"
RESUMO="${RESUMO:-sincronizacao das convencoes comuns}"

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"

# O ramo e descartavel: cada rodada o recria a partir da base. Nao faca commit
# nele a mao - a proxima sincronizacao o substitui.
git switch -C "$RAMO"
git add CONVENCOES-COMUNS.md CLAUDE.md
git commit -m "Sincroniza CONVENCOES-COMUNS.md com o repositorio canonico" -m "$RESUMO"
git fetch origin "$RAMO" || true
git push --force-with-lease origin "HEAD:$RAMO"

COMPARAR="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY}/compare/${BASE}...${RAMO}?expand=1"

ABERTO="$(gh pr list --head "$RAMO" --base "$BASE" --state open --json number --jq '.[0].number' 2>/dev/null || true)"
if [ -n "$ABERTO" ]; then
  echo "PR #$ABERTO ja estava aberto e recebeu o commit novo." | tee -a "$GITHUB_STEP_SUMMARY"
  exit 0
fi

CORPO="Sincronizacao automatica de \`CONVENCOES-COMUNS.md\` a partir de
[jmagomez/convencoes-claude](https://github.com/jmagomez/convencoes-claude).

O que mudou nesta rodada: ${RESUMO}.

A copia neste repositorio nao e fonte. Para alterar uma regra, altere o
arquivo canonico; a proxima rodada traz a mudanca para ca.

**Este PR nao tem CI.** Commit empurrado com o GITHUB_TOKEN nao dispara
workflow (o GitHub evita assim o laco infinito). So dois arquivos markdown
mudam, mas a regra de 'PR com CI verde' nao se aplica aqui, e e melhor dizer
isso do que deixar a ausencia passar por aprovacao."

if gh pr create --base "$BASE" --head "$RAMO" \
     --title "Sincroniza as convencoes comuns" --body "$CORPO" 2> /tmp/erro_pr.txt; then
  exit 0
fi

echo "Nao consegui abrir o PR pela API. Motivo relatado pelo gh:" | tee -a "$GITHUB_STEP_SUMMARY"
sed 's/^/    /' /tmp/erro_pr.txt | tee -a "$GITHUB_STEP_SUMMARY"
{
  echo
  echo "O ramo \`$RAMO\` esta publicado. Abra o PR em um clique:"
  echo
  echo "$COMPARAR"
  echo
  echo "Para que as proximas rodadas abram sozinhas: Settings > Actions > General >"
  echo "Workflow permissions > marcar \"Allow GitHub Actions to create and approve pull requests\"."
} | tee -a "$GITHUB_STEP_SUMMARY"

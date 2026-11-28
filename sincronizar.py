#!/usr/bin/env python3
"""Sincroniza CONVENCOES-COMUNS.md do repositorio canonico para este repositorio.

Roda dentro do workflow do repositorio de destino, depois de um segundo
actions/checkout ter trazido o repositorio canonico para .convencoes/.
Nao toca a rede de proposito: raw.githubusercontent.com serve conteudo velho
por minutos, e sincronizar uma versao antiga sem perceber e exatamente o tipo
de erro silencioso que estas convencoes existem para evitar.

Faz duas coisas, as duas idempotentes:

1. Copia o arquivo canonico para a raiz, se e so se os bytes diferirem.
2. Garante que o CLAUDE.md importa esse arquivo com a sintaxe @caminho, que o
   Claude Code expande. Procura o import fora de crase e de bloco cercado,
   porque `@CONVENCOES-COMUNS.md` entre crases e texto literal, nao import.

Contrato de saida, lido pelo passo seguinte do workflow:

  mudou=true|false  houve diferenca e os arquivos foram reescritos
  resumo=<linha>    o que mudou, para a mensagem de commit

Codigo 0 quando o repositorio ficou consistente (com ou sem mudanca).
Codigo 1 so quando ha algo que exige gente: fonte ausente, vazia ou truncada,
ou CLAUDE.md inexistente. Nesses casos nada e escrito.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# A fonte menor do que isto esta truncada. O arquivo real tem ~8 KB; o piso
# existe para pegar checkout pela metade e redirecionamento virado HTML, nao
# para validar conteudo.
TAMANHO_MINIMO = 500

ORIGEM_PADRAO = ".convencoes/CONVENCOES-COMUNS.md"
DESTINO = "CONVENCOES-COMUNS.md"
CLAUDE_MD = "CLAUDE.md"
IMPORT = f"@{DESTINO}"

# O bloco acrescentado ao CLAUDE.md e texto de leitura, nao comentario de
# codigo: por isso vai com acento, como o resto da prosa desses arquivos.
BLOCO = f"""
## Convenções comuns a todos os pipelines

{IMPORT}

Esse arquivo é uma cópia sincronizada de
https://github.com/jmagomez/convencoes-claude. Não edite a cópia daqui: a
próxima sincronização a sobrescreve sem avisar. Mude a fonte, e o workflow
"Sincronizar convenções" traz a mudança de volta.
"""


def sem_codigo(texto: str) -> str:
    """Remove blocos cercados e crases, que o parser de import tambem ignora."""
    texto = re.sub(r"^```.*?^```", "", texto, flags=re.S | re.M)
    texto = re.sub(r"~~~.*?~~~", "", texto, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", texto)


def importa(claude_md: str) -> bool:
    return IMPORT in sem_codigo(claude_md)


def escrever(caminho: Path, conteudo: str) -> None:
    """Escrita atomica: runner interrompido no meio nao deixa arquivo pela metade."""
    temporario = caminho.with_suffix(caminho.suffix + ".tmp")
    temporario.write_text(conteudo, encoding="utf-8", newline="\n")
    os.replace(temporario, caminho)


def publicar(mudou: bool, resumo: str) -> None:
    saida = os.environ.get("GITHUB_OUTPUT")
    linhas = f"mudou={'true' if mudou else 'false'}\nresumo={resumo}\n"
    if saida:
        with open(saida, "a", encoding="utf-8") as f:
            f.write(linhas)
    print(resumo)


def main(argv: list[str]) -> int:
    raiz = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    origem = raiz / os.environ.get("ORIGEM", ORIGEM_PADRAO)
    destino = raiz / DESTINO
    claude = raiz / CLAUDE_MD

    if not origem.is_file():
        print(f"ERRO: fonte nao encontrada em {origem}", file=sys.stderr)
        return 1

    novo = origem.read_text(encoding="utf-8")
    if len(novo.encode("utf-8")) < TAMANHO_MINIMO or not novo.startswith("# "):
        print(f"ERRO: fonte truncada ou irreconhecivel ({len(novo)} caracteres)", file=sys.stderr)
        return 1
    if not novo.endswith("\n"):
        novo += "\n"

    if not claude.is_file():
        print(f"ERRO: {CLAUDE_MD} nao existe neste repositorio", file=sys.stderr)
        return 1

    atual = destino.read_text(encoding="utf-8") if destino.is_file() else None
    texto_claude = claude.read_text(encoding="utf-8")

    feito = []
    if atual != novo:
        escrever(destino, novo)
        feito.append("copia nova" if atual is None else "conteudo atualizado")
    if not importa(texto_claude):
        if not texto_claude.endswith("\n"):
            texto_claude += "\n"
        escrever(claude, texto_claude + BLOCO)
        feito.append(f"import {IMPORT} acrescentado ao {CLAUDE_MD}")

    if not feito:
        publicar(False, "Nada a fazer: copia local ja identica a fonte.")
        return 0

    publicar(True, "; ".join(feito))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

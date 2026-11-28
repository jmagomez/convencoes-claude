"""Testes do sincronizador. Nenhum toca a rede.

Cada teste existe por causa de uma falha concreta que ja aconteceu ou que o
desenho torna provavel; o docstring diz qual.
"""

import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / "sincronizar.py"
FONTE = ("# Convencoes comuns\n\n" + "linha de conteudo real.\n" * 40)


def montar(tmp_path, claude="# CLAUDE\n\nconteudo.\n", fonte=FONTE, copia=None):
    (tmp_path / ".convencoes").mkdir()
    (tmp_path / ".convencoes" / "CONVENCOES-COMUNS.md").write_text(fonte, encoding="utf-8")
    if claude is not None:
        (tmp_path / "CLAUDE.md").write_text(claude, encoding="utf-8")
    if copia is not None:
        (tmp_path / "CONVENCOES-COMUNS.md").write_text(copia, encoding="utf-8")
    return tmp_path


def rodar(tmp_path):
    saida = tmp_path / "github_output"
    saida.touch()
    env = dict(os.environ, GITHUB_OUTPUT=str(saida))
    p = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)],
        capture_output=True, text=True, env=env,
    )
    out = dict(
        linha.split("=", 1) for linha in saida.read_text(encoding="utf-8").splitlines() if "=" in linha
    )
    return p, out


def test_primeira_vez_copia_e_acrescenta_import(tmp_path):
    """Repositorio virgem: precisa ganhar a copia E o import, num PR so."""
    montar(tmp_path)
    p, out = rodar(tmp_path)
    assert p.returncode == 0, p.stderr
    assert out["mudou"] == "true"
    assert (tmp_path / "CONVENCOES-COMUNS.md").read_text(encoding="utf-8") == FONTE
    assert "@CONVENCOES-COMUNS.md" in (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")


def test_segunda_rodada_nao_mexe_em_nada(tmp_path):
    """Escrita idempotente: rodada sem novidade nao pode gerar commit.

    Sem isto o cron semanal abre um PR vazio por semana e o alarme vira ruido
    - foi assim que 34 rodadas falharam em projeto_bloomberg sem nada errado.
    """
    montar(tmp_path)
    rodar(tmp_path)
    antes = {f.name: f.stat().st_mtime_ns for f in tmp_path.glob("*.md")}
    p, out = rodar(tmp_path)
    assert p.returncode == 0
    assert out["mudou"] == "false"
    assert {f.name: f.stat().st_mtime_ns for f in tmp_path.glob("*.md")} == antes


def test_fonte_truncada_para_na_hora(tmp_path):
    """Checkout pela metade nao pode virar sincronizacao de arquivo vazio."""
    montar(tmp_path, fonte="# Convencoes\n")
    p, out = rodar(tmp_path)
    assert p.returncode == 1
    assert not (tmp_path / "CONVENCOES-COMUNS.md").exists()


def test_fonte_virada_html_para_na_hora(tmp_path):
    """Redirecionamento ou pagina de erro no lugar do markdown."""
    montar(tmp_path, fonte="<!DOCTYPE html>\n" + "<p>erro</p>\n" * 60)
    p, _ = rodar(tmp_path)
    assert p.returncode == 1


def test_sem_claude_md_para_na_hora(tmp_path):
    """Repositorio sem CLAUDE.md nao e destino valido; melhor falhar visivel."""
    montar(tmp_path, claude=None)
    p, _ = rodar(tmp_path)
    assert p.returncode == 1
    assert not (tmp_path / "CONVENCOES-COMUNS.md").exists()


def test_import_entre_crases_nao_conta(tmp_path):
    """`@CONVENCOES-COMUNS.md` entre crases e texto literal, nao import.

    O parser do Claude Code ignora code spans. Se o script contasse a mencao
    como import, o repositorio ficaria sem carregar as convencoes e ninguem
    perceberia - falha silenciosa, que e o pior desfecho possivel aqui.
    """
    montar(tmp_path, claude="# CLAUDE\n\nMencione `@CONVENCOES-COMUNS.md` sem importar.\n")
    p, out = rodar(tmp_path)
    assert out["mudou"] == "true"
    texto = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert "\n@CONVENCOES-COMUNS.md\n" in texto


def test_import_em_bloco_cercado_nao_conta(tmp_path):
    """Mesma armadilha dentro de ``` ``` ."""
    montar(tmp_path, claude="# CLAUDE\n\n```\n@CONVENCOES-COMUNS.md\n```\n")
    _, out = rodar(tmp_path)
    assert out["mudou"] == "true"


def test_import_ja_presente_nao_duplica(tmp_path):
    """Import feito a mao antes do primeiro sync nao pode virar dois."""
    claude = "# CLAUDE\n\n@CONVENCOES-COMUNS.md\n"
    montar(tmp_path, claude=claude, copia=FONTE)
    p, out = rodar(tmp_path)
    assert out["mudou"] == "false"
    assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8").count("@CONVENCOES-COMUNS.md") == 1


def test_copia_editada_a_mao_volta_para_a_fonte(tmp_path):
    """A copia local nao e fonte: divergencia e desfeita, nao negociada."""
    montar(tmp_path, copia=FONTE.replace("linha de conteudo real.", "alguem editou aqui."))
    p, out = rodar(tmp_path)
    assert out["mudou"] == "true"
    assert (tmp_path / "CONVENCOES-COMUNS.md").read_text(encoding="utf-8") == FONTE


def test_fonte_sem_quebra_final_ganha_uma(tmp_path):
    """Senao o diff do primeiro sync acusa 'no newline at end of file' todo mes."""
    montar(tmp_path, fonte=FONTE.rstrip("\n"))
    rodar(tmp_path)
    assert (tmp_path / "CONVENCOES-COMUNS.md").read_text(encoding="utf-8").endswith("\n")


def test_nao_sobra_arquivo_temporario(tmp_path):
    """os.replace precisa consumir o .tmp; sobra vira lixo commitado."""
    montar(tmp_path)
    rodar(tmp_path)
    assert not list(tmp_path.glob("*.tmp"))

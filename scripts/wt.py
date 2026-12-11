#!/usr/bin/env python3
"""Guardas locais de Git. Execute na raiz da worktree, sob reserva exclusiva
das worktrees e refs envolvidas. Não é sandbox nem trava contra outro escritor:
Git, configuração, hooks e helpers são de confiança. Não testa, publica ou remove.
"""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


class Bloqueio(Exception):
    pass


def exigir(condicao, mensagem):
    if not condicao:
        raise Bloqueio(mensagem)


def git(pasta, *args, codigos=(0,), erro="Git não confirmou o estado solicitado.", timeout=None):
    # Nem stderr de hooks/transportes nem uma URL de get-url devem chegar ao log.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_TRACE")}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    p = subprocess.run(["git", "--no-optional-locks", "--no-replace-objects", *args],
                       cwd=pasta, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, timeout=timeout, shell=False)
    exigir(p.returncode in codigos, erro)
    return p


def diretorio(valor):
    caminho = Path(valor)
    exigir(caminho.is_absolute(), "Use caminhos absolutos.")
    caminho = caminho.resolve(strict=True)
    exigir(caminho.is_dir(), "Esperado um diretório existente.")
    return caminho


def git_dir(pasta, opcao):
    raw = git(pasta, "rev-parse", "--path-format=absolute", opcao).stdout
    return diretorio(os.fsdecode(raw.removesuffix(b"\n")))


def registro(repo, wt, branch):
    dados = git(repo, "worktree", "list", "--porcelain", "-z").stdout
    contador, achados = 0, []
    esperado = b"detached" if branch is None else b"branch refs/heads/" + os.fsencode(branch)
    for i, bloco in enumerate(dados.split(b"\0\0")):
        if not bloco:
            continue
        local, *campos = bloco.split(b"\0")
        exigir(local.startswith(b"worktree "), "Registro de worktrees ilegível.")
        contador += esperado in campos
        caminho = Path(os.fsdecode(local[len(b"worktree "):]))
        try:
            if caminho.is_absolute() and caminho.samefile(wt):
                achados.append((i, campos))
        except (FileNotFoundError, NotADirectoryError):  # outra entrada podável
            pass
    exigir(len(achados) == 1, "Worktree não registrada univocamente.")
    i, campos = achados[0]
    exigir(not any(c.partition(b" ")[0] in (b"locked", b"prunable", b"bare") for c in campos),
           "Worktree bloqueada, podável ou bare.")
    exigir(esperado in campos and (branch is None or contador == 1),
           "Branch/HEAD diferente ou branch ocupada em mais de uma worktree.")
    return i, campos


def contexto(a):
    desvios = ("GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_IMPLICIT_WORK_TREE GIT_INDEX_FILE "
               "GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE "
               "GIT_SHALLOW_FILE GIT_GRAFT_FILE GIT_REPLACE_REF_BASE GIT_CONFIG_PARAMETERS").split()
    exigir(not any(k in os.environ for k in desvios) and os.getenv("GIT_CONFIG_COUNT", "0") == "0",
           "Ambiente Git redirecionado; use o contexto normal da worktree.")
    repo, wt = diretorio(a.repo), diretorio(a.wt)
    exigir(Path.cwd().samefile(wt), "Execute na raiz exata de --wt.")
    comum = git_dir(repo, "--git-common-dir")
    bare = git(repo, "rev-parse", "--is-bare-repository").stdout == b"true\n"
    exigir(repo.samefile(comum if bare else git_dir(repo, "--show-toplevel")),
           "--repo não é a raiz do repositório.")
    exigir(wt.samefile(git_dir(wt, "--show-toplevel")) and comum.samefile(git_dir(wt, "--git-common-dir")),
           "Raiz ou repositório da worktree não confere.")
    i, campos = registro(repo, wt, a.branch)
    admin = git_dir(wt, "--absolute-git-dir")
    linked = not admin.samefile(comum)
    exigir(linked == (i != 0) and (linked or a.acao == "promote"),
           "A operação exige a worktree registrada correta; a primária só admite promote.")
    if linked:  # conferir as duas pontas: .git pode apontar à ficha de outra WT
        volta = admin / os.fsdecode((admin / "gitdir").read_bytes().removesuffix(b"\n"))
        exigir(admin.parent.samefile(comum / "worktrees") and volta.name == ".git" and volta.parent.samefile(wt),
               "Vínculo administrativo da worktree não confere.")
    head = cabeca(wt, a.branch)
    exigir(b"HEAD " + head.encode() in campos, "HEAD diverge do registro da worktree.")
    return wt, admin, comum, head


def oid(valor):
    exigir(re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", valor), "Esperado OID completo (40/64 hex).")
    return valor.lower()


def cabeca(wt, branch):
    ref = git(wt, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", codigos=(0, 1))
    correto = ref.returncode == 1 if branch is None else ref.stdout == b"refs/heads/" + os.fsencode(branch) + b"\n"
    exigir(correto, "Branch ou modo detached diferente do esperado.")
    return oid(git(wt, "rev-parse", "--verify", "HEAD^{commit}").stdout.decode("ascii").removesuffix("\n"))


def commit(wt, valor):
    s = oid(valor)
    exigir(git(wt, "rev-parse", "--verify", s + "^{commit}").stdout == (s + "\n").encode(),
           "OID não identifica diretamente um commit deste repositório.")
    return s


def limpa(wt, admin, comum, branch, descartavel=False, sem_ignorados=False):
    ativos = set(("MERGE_HEAD MERGE_MSG MERGE_MODE MERGE_AUTOSTASH AUTO_MERGE SQUASH_MSG "
                  "CHERRY_PICK_HEAD REVERT_HEAD REBASE_HEAD rebase-merge rebase-apply sequencer "
                  "BISECT_LOG BISECT_START BISECT_HEAD NOTES_MERGE_PARTIAL NOTES_MERGE_REF "
                  "NOTES_MERGE_WORKTREE").split())
    nomes = {p.name for p in admin.iterdir()}
    travas = [comum / "packed-refs.lock", comum / "reftable" / "tables.list.lock"]
    if branch is not None:
        travas.append(comum / "refs" / "heads" / (branch + ".lock"))
    exigir(not ativos.intersection(nomes) and not any(n.endswith(".lock") for n in nomes)
           and not any(os.path.lexists(p) for p in travas), "Operação Git em curso; preserve a worktree.")
    if (comum / "reftable").is_dir():  # alguns marcadores são refs, não arquivos soltos
        refs = git(wt, "for-each-ref", "--include-root-refs", "--format=%(refname)", *sorted(ativos)).stdout
        exigir(not refs, "Operação Git em curso; preserve a worktree.")
    status = git(wt, "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false", "status",
                 "--porcelain=v1", "-z", "--ignore-submodules=none", "--untracked-files=all",
                 *(["--ignored=matching"] if descartavel or sem_ignorados else [])).stdout
    exigir(not status, "Worktree contém mudanças ou arquivos a preservar.")
    for linha in git(wt, "ls-files", "-v", "--stage", "-z").stdout.split(b"\0"):
        if not linha:
            continue
        marca, _, entrada = linha.partition(b" ")
        exigir(len(marca) == 1 and marca.isupper() and marca != b"S", "Índice oculta arquivos; revisão manual.")
        if descartavel:
            exigir(not entrada.startswith(b"160000 "), "Worktree com submódulos; preserve e revise.")
    exigir(not descartavel or ("modules" not in nomes and not os.path.lexists(wt / ".gitmodules")),
           "Metadados de submódulo; preserve e revise.")


def publicado(wt, remoto, branch, head):
    exigir(branch is not None, "--pushed exige --branch.")
    exigir(os.fsencode(remoto) in git(wt, "remote").stdout.splitlines(), "Remoto não configurado.")
    urls = git(wt, "config", "--null", "--get-all", f"remote.{remoto}.url", erro="Remoto sem URL explícita.").stdout
    exigir(urls.endswith(b"\0") and urls.count(b"\0") == 1 and len(urls) > 1, "Exigida uma URL explícita de fetch.")
    ler = git(wt, "remote", "get-url", "--all", "--", remoto).stdout.removesuffix(b"\n")
    enviar = git(wt, "remote", "get-url", "--push", "--all", "--", remoto).stdout.removesuffix(b"\n")
    exigir(ler and ler == enviar and b"\n" not in ler and b"\r" not in ler,
           "Exigido um único endpoint idêntico de fetch e push.")
    ref = "refs/heads/" + branch
    linhas = git(wt, "ls-remote", "--exit-code", "--heads", "--refs", "--", remoto, ref,
                 erro="Não foi possível confirmar a branch no remoto.", timeout=60).stdout.splitlines()
    oids = [linha.partition(b"\t")[0] for linha in linhas if linha.partition(b"\t")[2] == os.fsencode(ref)]
    exigir(oids == [head.encode()], "HEAD não confirmado na branch exata do remoto.")


def pais(wt, candidato, base, tip):
    # Ler o objeto, não uma visualização de histórico simplificado ou substituído.
    cab = git(wt, "cat-file", "commit", candidato).stdout.partition(b"\n\n")[0]
    reais = [linha[7:] for linha in cab.split(b"\n") if linha.startswith(b"parent ")]
    exigir(reais == [base.encode(), tip.encode()], "Pais do candidato não são BASE,TIP nessa ordem.")


def executar(a):
    wt, admin, comum, head = contexto(a)
    if a.acao == "check":
        exigir(a.head is None or head == oid(a.head), "HEAD diferente do esperado.")
        if a.clean or a.disposable:
            limpa(wt, admin, comum, a.branch, a.disposable)
        if a.pushed is not None:
            publicado(wt, a.pushed, a.branch, head)
        return head

    base, tip = oid(a.base), commit(wt, a.tip)
    exigir(head == base, "BASE mudou; reconcilie antes de integrar.")
    exigir(git(wt, "rev-parse", "--is-shallow-repository").stdout == b"false\n" and
           not (comum / "info" / "grafts").exists(), "Histórico raso ou alterado; reconcilie manualmente.")
    exigir(git(wt, "merge-base", "--is-ancestor", tip, base, codigos=(0, 1)).returncode == 1,
           "TIP já integrado em BASE; reconcilie o registro.")
    opcoes = ["-c", "submodule.recurse=false", "merge", "--no-autostash", "--no-overwrite-ignore",
              "--no-squash", "--commit", "--verify", "--no-edit"]
    if a.acao == "promote":
        candidato = commit(wt, a.candidate)
        pais(wt, candidato, base, tip)
    limpa(wt, admin, comum, a.branch, sem_ignorados=a.acao == "candidate")
    exigir(cabeca(wt, a.branch) == base, "HEAD mudou durante a verificação; reconcilie.")
    if a.acao == "candidate":
        git(wt, *opcoes, "--no-ff", "-m", f"chore: integrar tarefa {tip[:12]}", tip,
            erro="Merge não confirmado; inspecione HEAD, MERGE_HEAD e conflitos na worktree de gate.")
        candidato = cabeca(wt, None)
        pais(wt, candidato, base, tip)
    else:
        git(wt, *opcoes, "--ff-only", candidato, erro="Fast-forward não confirmado; inspecione o destino.")
        exigir(cabeca(wt, a.branch) == candidato, "HEAD final não corresponde ao candidato.")
    limpa(wt, admin, comum, a.branch, sem_ignorados=a.acao == "candidate")
    return candidato


class CLI(argparse.ArgumentParser):
    def error(self, message):  # argparse poderia ecoar argumentos sensíveis
        self.exit(2, "Erro: argumentos inválidos; consulte --help.\n")


def argumentos():
    parser = CLI(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="acao", required=True)
    for nome, descricao in (("check", "Confere uma worktree vinculada."),
                            ("candidate", "Cria um merge de dois pais em gate detached sem arquivos ignorados."),
                            ("promote", "Avança a branch local por FF após os checks do operador.")):
        p = sub.add_parser(nome, help=descricao, description=descricao, allow_abbrev=False)
        p.add_argument("--repo", required=True, help="raiz absoluta do repositório de referência")
        p.add_argument("--wt", required=True, help="raiz absoluta da worktree; deve ser o cwd")
        if nome == "check":
            modo = p.add_mutually_exclusive_group(required=True)
            modo.add_argument("--branch", help="nome curto e exato da branch")
            modo.add_argument("--detached", action="store_true", help="exigir HEAD detached")
            p.add_argument("--head", metavar="OID", help="exigir este commit")
            estado = p.add_mutually_exclusive_group()
            estado.add_argument("--clean", action="store_true", help="recusar operação ou mudanças, inclusive untracked")
            estado.add_argument("--disposable", action="store_true", help="também recusar ignorados e submódulos")
            p.add_argument("--pushed", metavar="REMOTE", help="conferir HEAD de --branch diretamente no remoto")
        else:
            p.add_argument("--base", required=True, metavar="OID", help="HEAD esperado do destino")
            p.add_argument("--tip", required=True, metavar="OID", help="commit da tarefa")
            if nome == "promote":
                p.add_argument("--branch", required=True, help="nome curto e exato da branch de destino")
                p.add_argument("--candidate", required=True, metavar="OID", help="merge já testado pelo operador")
            else:
                p.set_defaults(branch=None)
    return parser.parse_args()


if __name__ == "__main__":
    try:
        print(json.dumps({"head": executar(argumentos())}))
    except Bloqueio as exc:
        sys.exit(f"Erro: {exc}")
    except KeyboardInterrupt:
        print("Interrompido; inspecione HEAD e a worktree antes de prosseguir.", file=sys.stderr)
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        sys.exit("Erro: não foi possível verificar o ambiente ou concluir a operação Git.")

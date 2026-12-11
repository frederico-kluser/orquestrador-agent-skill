"""Integração offline: Python 3.10+ e Git. Rode: python -B tests/test_fluxo.py -v

Os eventos READY/FIX são entradas do cenário, não mensagens simuladas do DSH.
O que se verifica aqui é o protocolo Git, incluindo a CLI real e os testes do merge.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "wt.py"
TESTE_DO_PROJETO = """\
import unittest
from pathlib import Path

class Limites(unittest.TestCase):
    def test_valor_cabe_no_limite(self):
        valor = int(Path('valor').read_text())
        limite = int(Path('limite').read_text())
        self.assertLessEqual(valor, limite, 'valor excede o limite')

if __name__ == '__main__':
    unittest.main()
"""


@dataclass(frozen=True)
class Tarefa:
    wt: Path
    branch: str

    @property
    def ref(self):
        return "refs/heads/" + self.branch


class FluxoGit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HELPER.is_file():
            raise FileNotFoundError(f"Guardião sob teste ausente: {HELPER}")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="orq git ")
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name).resolve()
        self.repo = self.raiz / "destino"
        self.bare = self.raiz / "origin.git"
        self.num_gate = 0
        home = self.raiz / "home"
        modelo = self.raiz / "modelo-vazio"
        home.mkdir()
        modelo.mkdir()
        config = home / "gitconfig"
        config.write_text(
            "[user]\n\tname = Fixture\n\temail = fixture@example.invalid\n"
            "[core]\n\tautocrlf = false\n", encoding="utf-8"
        )
        # Lista positiva: nem GIT_DIR/GIT_INDEX_FILE, includes, helpers de
        # credenciais, templates/hooks, traces, tokens ou PYTHONPATH do usuário.
        chaves = ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE")
        self.env = {k: os.environ[k] for k in chaves if k in os.environ}
        self.env.update(
            HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home),
            APPDATA=str(home), LOCALAPPDATA=str(home), GIT_CONFIG_GLOBAL=str(config),
            GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1", GIT_TEMPLATE_DIR=str(modelo),
            GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", GIT_MERGE_AUTOEDIT="no",
            GIT_CEILING_DIRECTORIES=str(self.raiz), PYTHONNOUSERSITE="1",
            TMPDIR=str(self.raiz), TMP=str(self.raiz), TEMP=str(self.raiz), LC_ALL="C",
        )
        self.git(self.raiz, "init", "-b", "main", self.repo)
        for nome, texto in {"valor": "1\n", "limite": "10\n", ".gitignore": "*.local\n",
                           "test_limites.py": TESTE_DO_PROJETO}.items():
            (self.repo / nome).write_text(texto, encoding="utf-8")
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-m", "test: baseline isolada")
        self.inicial = self.head(self.repo)
        # Semeia main no bare por clone, não por push. Depois ninguém publica main.
        self.git(self.raiz, "clone", "--bare", "--no-local", self.repo, self.bare)
        self.git(self.repo, "remote", "add", "origin", self.bare)

    def cmd(self, cwd, *args, ok=True):
        self.assertTrue(cwd.resolve().is_relative_to(self.raiz), f"cwd externo: {cwd}")
        argv = list(map(str, args))
        r = subprocess.run(argv, cwd=cwd, env=self.env, stdin=subprocess.DEVNULL,
                           capture_output=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(r.returncode == 0, ok,
                         f"{cwd} > {argv!r}\nexit={r.returncode}\n{r.stdout}\n{r.stderr}")
        return r

    def git(self, cwd, *args):
        return self.cmd(cwd, "git", *args).stdout.strip()

    def head(self, wt):
        return self.git(wt, "rev-parse", "HEAD")

    def ponta(self, repo, ref):
        # Lê diretamente o repositório indicado, nunca infere o bare da tracking ref.
        linhas = self.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", ref)
        return dict(l.split() for l in linhas.splitlines()).get(ref)

    def cli(self, verbo, wt, *args, repo=None, cwd=None, ok=True):
        r = self.cmd(cwd or wt, sys.executable, "-B", HELPER, verbo, "--repo", repo or self.repo,
                     "--wt", wt, *args, ok=ok)
        if ok:
            resposta = json.loads(r.stdout)
            self.assertEqual(resposta["head"], self.head(wt))
            return resposta["head"]

    def tarefa(self, id_):
        t = Tarefa(self.raiz / id_, "feat/lote-" + id_)
        self.git(self.repo, "worktree", "add", "-b", t.branch, t.wt, self.inicial)
        return t

    def commit(self, wt, arquivo, texto):
        (wt / arquivo).write_text(texto, encoding="utf-8")
        self.git(wt, "add", "--", arquivo)
        self.git(wt, "commit", "-m", f"test: altera {arquivo}")
        return self.head(wt)

    def check(self, t, *args, **kw):
        return self.cli("check", t.wt, "--branch", t.branch, *args, **kw)

    def publicar(self, t, tip, anterior=None):
        self.check(t, "--head", tip, "--clean")
        if anterior is not None:
            self.assertNotEqual(tip, anterior)
            self.git(t.wt, "merge-base", "--is-ancestor", anterior, tip)
        self.git(t.wt, "push", "--no-follow-tags", "--recurse-submodules=no",
                 f"--force-with-lease={t.ref}:{anterior or ''}", "origin", f"{tip}:{t.ref}")
        self.assertEqual(self.ponta(self.bare, t.ref), tip)
        self.check(t, "--head", tip, "--clean", "--pushed", "origin")

    def gate(self, base):
        self.num_gate += 1
        wt = self.raiz / f"gate-{self.num_gate}"
        self.git(self.repo, "worktree", "add", "--detach", "--", wt, base)
        return wt

    def candidato(self, gate, base, tip):
        cand = self.cli("candidate", gate, "--base", base, "--tip", tip)
        self.assertEqual(self.git(gate, "show", "-s", "--format=%P", "HEAD").split(), [base, tip])
        self.cli("check", gate, "--detached", "--head", cand, "--clean")
        self.assertEqual(self.head(self.repo), base, "criar candidato mudou o destino")
        return cand

    def promover(self, base, tip, cand, ok=True):
        head = self.cli("promote", self.repo, "--branch", "main", "--base", base,
                        "--tip", tip, "--candidate", cand, ok=ok)
        if ok:
            self.assertEqual(head, cand, "promoção não usou exatamente o SHA testado")
        self.assertEqual(self.ponta(self.bare, "refs/heads/main"), self.inicial)

    def regressao(self, wt, ok=True):
        r = self.cmd(wt, sys.executable, "-B", "test_limites.py", ok=ok)
        self.assertIn("Ran 1 test", r.stderr)
        if not ok:
            self.assertEqual(r.returncode, 1)
            self.assertIn("valor excede o limite", r.stderr)

    def remover_gate(self, gate, head):
        self.cli("check", gate, "--detached", "--head", head, "--disposable")
        self.git(self.repo, "worktree", "remove", gate)
        self.assertFalse(gate.exists())

    def aceitar(self, t, base, tip):
        g = self.gate(base)
        cand = self.candidato(g, base, tip)
        self.regressao(g)
        self.cli("check", g, "--detached", "--head", cand, "--clean")
        self.check(t, "--head", tip, "--clean", "--pushed", "origin")
        self.promover(base, tip, cand)
        self.remover_gate(g, cand)
        return cand

    def apagar_remota(self, t, tip, ok=True):
        self.cmd(t.wt, "git", "push", "--no-follow-tags", "--recurse-submodules=no",
                 f"--force-with-lease={t.ref}:{tip}", "origin", ":" + t.ref, ok=ok)

    def limpar_aceita(self, t, tip):
        self.git(self.repo, "merge-base", "--is-ancestor", tip, "HEAD")
        self.check(t, "--head", tip, "--disposable", "--pushed", "origin")
        self.apagar_remota(t, tip)
        self.assertIsNone(self.ponta(self.bare, t.ref))
        self.check(t, "--head", tip, "--disposable")
        self.git(self.repo, "worktree", "remove", t.wt)
        self.assertFalse(t.wt.exists())
        registro = self.git(self.repo, "worktree", "list", "--porcelain").splitlines()
        self.assertNotIn("branch " + t.ref, registro)
        self.git(self.repo, "update-ref", "--no-deref", "-d", t.ref, tip)
        self.assertIsNone(self.ponta(self.repo, t.ref))

    def test_ready_02_antes_de_01_rejeicao_correcao_e_bloqueio_preservado(self):
        baseline = self.gate(self.inicial)
        self.regressao(baseline)
        self.remover_gate(baseline, self.inicial)
        t1, t2, t3 = (self.tarefa(i) for i in ("t01", "t02", "t03"))
        # T3 esbarrou em dependência externa. Há trabalho, mas nenhum READY elegível.
        tip3 = self.commit(t3.wt, "pendencia", "aguarda decisão\n")
        self.publicar(t3, tip3)
        rascunho = t3.wt / "rascunho.local"
        rascunho.write_bytes(b"trabalho ainda nao entregue")

        # READY(T2) chega primeiro, embora T1 tenha sido alocada antes.
        tip2 = self.commit(t2.wt, "limite", "5\n")
        self.regressao(t2.wt)
        self.publicar(t2, tip2)
        aceito2 = self.aceitar(t2, self.inicial, tip2)
        self.limpar_aceita(t2, tip2)

        # READY(T1): 9 <= 10 na tarefa; no merge limpo sobre T2, 9 > 5.
        tip1 = self.commit(t1.wt, "valor", "9\n")
        self.regressao(t1.wt)
        self.publicar(t1, tip1)
        g = self.gate(aceito2)
        rejeitado = self.candidato(g, aceito2, tip1)
        self.regressao(g, ok=False)
        self.remover_gate(g, rejeitado)  # merge já commitado: não cabe merge --abort.
        self.assertEqual(self.head(self.repo), aceito2)
        self.assertEqual((self.repo / "valor").read_text(), "1\n")
        self.check(t1, "--head", tip1, "--clean", "--pushed", "origin")

        # FIX no mesmo checkout e branch. O commit anterior não foi reescrito.
        novo = self.commit(t1.wt, "valor", "4\n")
        self.assertEqual(self.git(t1.wt, "rev-parse", "HEAD^"), tip1)
        self.regressao(t1.wt)
        self.publicar(t1, novo, anterior=tip1)
        self.aceitar(t1, aceito2, novo)
        self.limpar_aceita(t1, novo)

        self.regressao(self.repo)
        historico = self.git(self.repo, "rev-list", "main").splitlines()
        self.assertNotIn(rejeitado, historico)
        self.assertNotIn(tip3, historico)
        self.assertFalse((self.repo / "pendencia").exists())
        self.check(t3, "--head", tip3, "--pushed", "origin")
        self.assertEqual(self.ponta(self.bare, t3.ref), tip3)
        self.assertEqual(rascunho.read_bytes(), b"trabalho ainda nao entregue")
        self.assertEqual(self.ponta(self.bare, "refs/heads/main"), self.inicial)

    def test_check_exige_raiz_exata_mesmo_repo_branch_e_sha(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "novo", "1\n")
        subdir = t.wt / "subdir"
        subdir.mkdir()
        outro = self.raiz / "clone"
        self.git(self.raiz, "clone", "--no-local", "--branch", t.branch, self.repo, outro)
        self.check(t, "--head", tip, "--clean")
        self.check(t, "--head", self.inicial, ok=False)
        self.cli("check", t.wt, "--branch", "main", ok=False)
        self.cli("check", t.wt, "--detached", ok=False)
        self.check(t, repo=outro, ok=False)      # mesma branch e SHA, outro common-dir
        self.check(t, cwd=self.repo, ok=False)   # --wt certo, processo na WT errada
        self.check(t, cwd=subdir, ok=False)      # estar sob a WT também não basta
        self.cli("check", subdir, "--branch", t.branch, ok=False)
        self.assertEqual(self.head(t.wt), tip)
        self.assertEqual(self.head(self.repo), self.inicial)
        self.assertEqual(self.head(outro), tip)

    def test_check_distingue_sujeira_index_nao_rastreado_e_ignorado(self):
        t = self.tarefa("t01")
        valor = t.wt / "valor"
        valor.write_bytes(b"2\n")
        self.check(t, "--clean", ok=False)
        self.assertEqual(valor.read_bytes(), b"2\n")
        self.git(t.wt, "add", "--", "valor")
        self.check(t, "--clean", ok=False)
        self.assertEqual(self.git(t.wt, "show", ":valor"), "2")
        self.git(t.wt, "restore", "--source=HEAD", "--staged", "--worktree", "--", "valor")
        self.git(t.wt, "config", "status.showUntrackedFiles", "no")
        for nome, flag in (("rascunho", "--clean"), ("rascunho.local", "--disposable")):
            with self.subTest(arquivo=nome):
                p = t.wt / nome
                p.write_bytes(b"preservar")
                self.check(t, flag, ok=False)
                self.assertEqual(p.read_bytes(), b"preservar")
                p.unlink()
        self.check(t, "--disposable", "--head", self.inicial)

    def test_conflito_deixa_merge_head_apenas_no_gate_e_aborta_ali(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "valor", "3\n")
        self.publicar(t, tip)
        base = self.commit(self.repo, "valor", "2\n")
        g = self.gate(base)
        self.cli("candidate", g, "--base", base, "--tip", tip, ok=False)
        self.assertEqual(self.head(g), base)
        self.assertEqual(self.git(g, "rev-parse", "MERGE_HEAD"), tip)
        self.assertEqual(self.git(g, "diff", "--diff-filter=U", "--name-only"), "valor")
        for wt, head in ((self.repo, base), (t.wt, tip)):
            self.assertEqual(self.head(wt), head)
            self.assertEqual(self.git(wt, "status", "--porcelain"), "")
            self.assertEqual(self.cmd(wt, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD",
                                      ok=False).returncode, 1)
        self.git(g, "merge", "--abort")
        self.remover_gate(g, base)
        self.assertEqual(self.head(self.repo), base)
        self.check(t, "--head", tip, "--clean", "--pushed", "origin")

    def test_candidate_exige_gate_vinculado_destacado_limpo_e_em_base(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "novo", "1\n")
        base = self.inicial
        anexada = self.tarefa("outra")  # vinculada e limpa, mas não detached
        self.cli("candidate", anexada.wt, "--base", base, "--tip", tip, ok=False)
        self.assertEqual(self.head(anexada.wt), base)
        self.git(self.repo, "switch", "--detach", base)  # detached, mas é a principal
        self.cli("candidate", self.repo, "--base", base, "--tip", tip, ok=False)
        self.assertEqual(self.head(self.repo), base)
        self.git(self.repo, "switch", "main")
        g = self.gate(base)
        self.cli("candidate", g, "--base", tip, "--tip", base, ok=False)
        rascunho = g / "rascunho"
        rascunho.write_bytes(b"preservar")
        self.cli("candidate", g, "--base", base, "--tip", tip, ok=False)
        self.assertEqual(rascunho.read_bytes(), b"preservar")
        self.assertEqual(self.head(g), base)
        self.assertEqual(self.head(self.repo), base)

    def test_promover_rejeita_pais_falsos_destino_sujo_e_base_obsoleta(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "novo", "1\n")
        base = self.inicial
        g = self.gate(base)
        cand = self.candidato(g, base, tip)
        # TIP é fast-forward de BASE, mas não é o merge de dois pais.
        self.promover(base, tip, tip, ok=False)
        # Mesmo conteúdo e dois pais; ordem inversa não comprova BASE + TIP.
        arvore = self.git(g, "rev-parse", "HEAD^{tree}")
        inverso = self.git(g, "commit-tree", arvore, "-p", tip, "-p", base, "-m", "pais invertidos")
        self.promover(base, tip, inverso, ok=False)
        self.assertEqual(self.head(self.repo), base)
        nota = self.repo / "pendente"
        nota.write_bytes(b"nao tocar")
        self.promover(base, tip, cand, ok=False)
        self.assertEqual(nota.read_bytes(), b"nao tocar")
        self.assertEqual(self.head(self.repo), base)
        nota.unlink()
        # Outro integrador avançou main a TIP. Um simples --ff-only ainda aceitaria
        # CAND (TIP é seu segundo pai); o guardião precisa conferir HEAD == BASE.
        self.git(self.repo, "merge", "--ff-only", tip)
        self.promover(base, tip, cand, ok=False)
        self.assertEqual(self.head(self.repo), tip)
        self.assertEqual(self.git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(self.head(g), cand)

    def test_ignorado_que_agora_seria_rastreado_sobrevive_no_gate_e_no_destino(self):
        t = self.tarefa("t01")
        nome = "config.local"
        (t.wt / nome).write_bytes(b"conteudo do candidato\n")
        self.git(t.wt, "add", "-f", "--", nome)
        self.git(t.wt, "commit", "-m", "test: passa a rastrear config")
        tip = self.head(t.wt)
        base = self.commit(self.repo, "independente", "força um merge não trivial\n")
        for verbo in ("candidate", "promote"):
            with self.subTest(operacao=verbo):
                alvo = self.gate(base) if verbo == "candidate" else self.repo
                p = alvo / nome
                p.write_bytes(b"configuracao privada\n")
                self.assertEqual(self.git(alvo, "status", "--porcelain"), "")
                if verbo == "candidate":
                    self.cli(verbo, alvo, "--base", base, "--tip", tip, ok=False)
                else:
                    cand = self.candidato(self.gate(base), base, tip)
                    self.promover(base, tip, cand, ok=False)
                self.assertEqual(self.head(alvo), base)
                self.assertEqual(p.read_bytes(), b"configuracao privada\n")
                self.assertEqual(self.git(alvo, "ls-files", "--", nome), "")

    def test_lease_falha_se_terceiro_avancar_apos_preflight_de_limpeza(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "novo", "1\n")
        self.publicar(t, tip)
        cand = self.aceitar(t, self.inicial, tip)
        self.check(t, "--head", tip, "--disposable", "--pushed", "origin")

        terceiro = self.raiz / "terceiro"
        self.git(self.raiz, "clone", "--no-local", "--branch", t.branch, self.bare, terceiro)
        alheio = self.commit(terceiro, "preservar", "trabalho alheio\n")
        self.git(terceiro, "push", "origin", "HEAD:" + t.ref)
        tracking = "refs/remotes/origin/" + t.branch
        self.assertEqual(self.ponta(self.repo, tracking), tip)
        self.apagar_remota(t, tip, ok=False)
        self.check(t, "--head", tip, "--pushed", "origin", ok=False)
        self.assertEqual(self.ponta(self.bare, t.ref), alheio)
        self.assertEqual(self.ponta(self.repo, tracking), tip)
        self.assertEqual(self.head(t.wt), tip)
        self.assertEqual(self.ponta(self.repo, t.ref), tip)
        self.assertEqual(self.head(self.repo), cand)  # feita, limpeza pendente

    def test_pushed_nao_confia_no_fetch_quando_pushurl_e_outro(self):
        t = self.tarefa("t01")
        tip = self.commit(t.wt, "novo", "1\n")
        self.publicar(t, tip)
        alternativo = self.raiz / "outro.git"
        self.git(self.raiz, "init", "--bare", alternativo)
        self.git(t.wt, "remote", "set-url", "--push", "origin", alternativo)
        self.check(t, "--head", tip, "--pushed", "origin", ok=False)
        self.assertIsNone(self.ponta(alternativo, t.ref))
        self.assertEqual(self.ponta(self.bare, t.ref), tip)
        self.assertEqual(self.head(t.wt), tip)


if __name__ == "__main__":
    unittest.main()

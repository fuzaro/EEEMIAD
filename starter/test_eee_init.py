"""Tests for starter/eee_init.py: the project it creates, and what it refuses."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
INIT = HERE / "eee_init.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(INIT), *args, "--yes"], capture_output=True, text=True, stdin=subprocess.DEVNULL)


def _inputs(root: Path) -> Path:
    d = root / "inputs-src"
    (d / "screens").mkdir(parents=True)
    (d / "db.sql").write_text("CREATE TABLE box (id int);\n", encoding="utf-8")
    (d / "screens" / "list.html").write_text("<table></table>\n", encoding="utf-8")
    (d / ".hidden").write_text("x", encoding="utf-8")
    return d


def test_creates_the_governance_tree_kit_gate_and_named_documents():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        r = _run(str(dest), "--name", "Box Archive", "--description", "Tracks boxes.", "--no-git")
        assert r.returncode == 0, r.stdout + r.stderr
        for rel in ["AGENTS.md", "CLAUDE.md", "Plan/docs/pedido.md", "Plan/docs/matriz-pedido-arco.md", "Plan/docs/principios.md",
                    "Plan/decisions/.gitkeep", "specs/charters/.gitkeep", "tests/adversarial/.gitkeep", "eee/log.md",
                    "eee/state/STATE.md", "eee/state/decisions-operator.md", "eee/kit/VERSION", "tools/gate.sh", "tools/gate.env",
                    "tools/eee/verify_hierarchy.py", "tools/eee/typescript/verify_hierarchy_ts.py"]:
            assert (dest / rel).is_file(), rel
        agents = (dest / "AGENTS.md").read_text(encoding="utf-8")
        assert agents.startswith("# AGENTS.md · Box Archive") and "Tracks boxes." in agents
        assert "@AGENTS.md" in (dest / "CLAUDE.md").read_text(encoding="utf-8")
        kit = sorted(p.name for p in (dest / "eee/kit/templates").glob("*.md"))
        assert kit == sorted(p.name for p in (HERE.parent / "templates/pt").glob("*.md"))
        assert re.search(r"^origin: EEEMIAD v\d+\.\d+\.\d+", (dest / "eee/kit/VERSION").read_text(encoding="utf-8"), re.M)


def test_every_path_cited_in_the_generated_agents_md_exists():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        assert _run(str(dest), "--no-git").returncode == 0
        text = (dest / "AGENTS.md").read_text(encoding="utf-8")
        cited = {m for m in re.findall(r"`((?:eee|Plan|specs|tools)/[\w./-]*)`", text)}
        assert cited, "AGENTS.md cites no path"
        missing = [c for c in cited if not (dest / c).exists()]
        assert not missing, missing


def test_journal_entry_one_records_the_real_gate_result():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        assert _run(str(dest), "--no-git").returncode == 0
        row = [l for l in (dest / "eee/log.md").read_text(encoding="utf-8").splitlines() if l.startswith("| 1 |")]
        assert len(row) == 1 and "AAAA-MM-DD" not in row[0]
        assert "FAILED: 1 step(s); esperado na fundação" in row[0]  # no tests yet: R2 fails, and only R2
        gate = subprocess.run(["bash", str(dest / "tools/gate.sh")], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "PYTHON": sys.executable})
        assert gate.returncode == 1 and "PASS  hierarchy of truth" in gate.stdout


def test_gate_turns_green_once_a_paired_test_exists():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        assert _run(str(dest), "--no-git").returncode == 0
        (dest / "tests/unit/test_box.py").write_text("def test_box_ok(): pass\ndef test_box_rejects_empty(): pass\n", encoding="utf-8")
        gate = subprocess.run(["bash", str(dest / "tools/gate.sh")], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "PYTHON": sys.executable})
        assert gate.returncode == 0, gate.stdout


def test_inputs_are_copied_and_inventoried_with_hidden_files_skipped():
    with tempfile.TemporaryDirectory() as t:
        src = _inputs(Path(t))
        dest = Path(t) / "proj"
        assert _run(str(dest), "--inputs", str(src), "--no-git").returncode == 0
        assert (dest / "Plan/docs/insumos/db.sql").is_file() and (dest / "Plan/docs/insumos/screens/list.html").is_file()
        assert not (dest / "Plan/docs/insumos/.hidden").exists()
        inv = (dest / "Plan/docs/insumos/README.md").read_text(encoding="utf-8")
        assert "`db.sql`" in inv and "`screens/list.html`" in inv and "Nível 1" in inv


def test_private_inputs_are_inventoried_but_never_copied():
    with tempfile.TemporaryDirectory() as t:
        src = _inputs(Path(t))
        dest = Path(t) / "proj"
        assert _run(str(dest), "--inputs", str(src), "--private", "--lang", "en", "--no-git").returncode == 0
        copied = [p for p in (dest / "Plan/docs/inputs").rglob("*") if p.is_file()]
        assert [p.name for p in copied] == ["README.md"]
        assert "CREATE TABLE" not in "".join(p.read_text(encoding="utf-8") for p in dest.rglob("*.md"))
        assert "Private inputs stay out of the repository" in (dest / "AGENTS.md").read_text(encoding="utf-8")
        assert str(src) in (dest / "eee/state/STATE.md").read_text(encoding="utf-8")


def test_refuses_an_existing_eee_project_and_never_overwrites():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        dest.mkdir()
        (dest / "README.md").write_text("mine\n", encoding="utf-8")
        assert _run(str(dest), "--no-git").returncode == 0
        assert (dest / "README.md").read_text(encoding="utf-8") == "mine\n"
        r = _run(str(dest), "--no-git")
        assert r.returncode == 2 and "AGENTS.md" in r.stdout


def test_refuses_missing_inputs_and_a_destination_inside_eeemiad():
    with tempfile.TemporaryDirectory() as t:
        assert _run(str(Path(t) / "p"), "--inputs", str(Path(t) / "nope"), "--no-git").returncode == 2
        assert not (Path(t) / "p").exists()
    assert _run(str(HERE / "tmp-project"), "--no-git").returncode == 2
    assert not (HERE / "tmp-project").exists()


def test_creates_a_git_repository_with_a_first_commit():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        env_cfg = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        r = _run(str(dest))
        assert r.returncode == 0
        log = subprocess.run(["git", *env_cfg, "-C", str(dest), "log", "--oneline"], capture_output=True, text=True)
        status = subprocess.run(["git", "-C", str(dest), "status", "--porcelain"], capture_output=True, text=True).stdout
        if log.returncode == 0:  # commit needs a git identity; without one the files stay staged
            assert "eee_init" in log.stdout and status == ""
        else:
            assert "git commit" in r.stdout


DUAL = HERE.parent.parent / "EEEMIAD-dual"


def _cited_paths_missing(dest: Path, files) -> list:
    missing = []
    for f in files:
        for ref in re.findall(r"`((?:eee|tools|Plan|specs)/[^`<\s]*)`", f.read_text(encoding="utf-8")):
            if not (dest / ref).exists():
                missing.append(f"{f.relative_to(dest)} -> {ref}")
    return missing


import pytest  # noqa: E402


@pytest.mark.skipif(not (DUAL / "kit").is_dir(), reason="EEEMIAD-dual clone not found next to EEEMIAD")
def test_dual_installs_playbooks_templates_and_adapters_with_no_dead_path():
    for lang in ("pt", "en"):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t) / "proj"
            r = _run(str(dest), "--dual", str(DUAL), "--lang", lang, "--no-git")
            assert r.returncode == 0, r.stdout + r.stderr
            assert sorted(p.name for p in (dest / "eee/playbooks").glob("*.md")) == \
                sorted(p.name for p in (DUAL / "kit/playbooks" / lang).glob("*.md"))
            assert not (dest / "eee/playbooks/README.md").exists()
            for tpl in (DUAL / "templates" / lang).glob("*.md"):
                assert (dest / "eee/kit/templates" / tpl.name).is_file(), tpl.name
            adapters = list((dest / ".claude").rglob("*.md"))
            assert len(adapters) == 10
            assert all(len(a.read_text(encoding="utf-8").splitlines()) <= 20 for a in adapters)  # thin adapters (dual doc 04 §4)
            assert all("eee/playbooks/" in a.read_text(encoding="utf-8") for a in adapters)
            files = list((dest / "eee/playbooks").glob("*.md")) + adapters + [dest / "AGENTS.md"]
            assert _cited_paths_missing(dest, files) == []
            assert "dual_origin: EEEMIAD-dual v" in (dest / "eee/kit/VERSION").read_text(encoding="utf-8")
            assert re.search(r"^(modo|mode): dual", (dest / "eee/state/STATE.md").read_text(encoding="utf-8"), re.M)


def test_dual_refuses_a_folder_without_the_kit_and_an_unknown_harness():
    with tempfile.TemporaryDirectory() as t:
        assert _run(str(Path(t) / "p"), "--dual", t, "--no-git").returncode == 2
        assert _run(str(Path(t) / "q"), "--harness", "claude,cobol", "--no-git").returncode == 2
        assert not (Path(t) / "p").exists() and not (Path(t) / "q").exists()


def test_harness_choice_writes_only_the_adapters_asked_for():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        r = _run(str(dest), "--harness", "codex,gemini", "--no-git")
        assert r.returncode == 0 and "AGENTS.md" in r.stdout
        assert (dest / "GEMINI.md").read_text(encoding="utf-8").startswith("@AGENTS.md")
        assert not (dest / "CLAUDE.md").exists() and not (dest / ".claude").exists()


@pytest.mark.skipif(not (DUAL / "kit/herdr").is_dir(), reason="EEEMIAD-dual with kit/herdr not found next to EEEMIAD")
def test_herdr_installs_orchestrator_reading_round_checker_and_lock():
    for lang in ("pt", "en"):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t) / "proj"
            r = _run(str(dest), "--herdr", "--harness", "claude,codex,antigravity", "--lang", lang, "--no-git")
            assert r.returncode == 0, r.stdout + r.stderr
            assert "herdr" in r.stdout and "agy" in r.stdout  # orchestrator prompt with herdr kinds
            for rel in ["eee/playbooks/orchestrator.md", "eee/handoff/r1/01-reading-package.md", "tools/eee/check_reading.py",
                        "tools/eee/test_check_reading.py", ".claude/settings.json", ".claude/skills/eee-orchestrator/SKILL.md"]:
                assert (dest / rel).is_file(), rel
            deny = __import__("json").loads((dest / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
            assert "Bash(herdr pane send-keys:*)" in deny and "Bash(herdr agent send-keys:*)" in deny
            state = (dest / "eee/state/STATE.md").read_text(encoding="utf-8")
            assert re.search(r"^(transporte|transport): herdr", state, re.M) and "eee/handoff/r1/" in state
            assert "| `eee/handoff/` |" in (dest / "AGENTS.md").read_text(encoding="utf-8")
            files = [dest / "eee/playbooks/orchestrator.md", dest / "eee/handoff/r1/01-reading-package.md", dest / "AGENTS.md"]
            assert _cited_paths_missing(dest, files) == []
            # the installed checker reads the facts of this very project: a right answer passes, a wrong one fails
            sys.path.insert(0, str(dest / "tools/eee"))
            try:
                import check_reading
                exp = check_reading.expected(dest)
                assert exp["gate_command"] == "tools/gate.sh" and exp["hard_rules"] == "8" and exp["open_pending"]
                good = ("```yaml\nname: a1\nharness: codex\nmodel: m\nfiles_read: [AGENTS.md]\ngate_command: tools/gate.sh\n"
                        f"hard_rules: 8\nopen_pending: {exp['open_pending']}\n```\n")
                (dest / "eee/handoff/r1/r-a1.md").write_text(good, encoding="utf-8")
                (dest / "eee/handoff/r1/r-b1.md").write_text(good.replace("a1", "b1").replace("hard_rules: 8", "hard_rules: 7"), encoding="utf-8")
                assert check_reading.check_answer(dest / "eee/handoff/r1/r-a1.md", root=dest) == []
                assert check_reading.check_answer(dest / "eee/handoff/r1/r-b1.md", root=dest) != []
            finally:
                sys.path.pop(0)
                sys.modules.pop("check_reading", None)
            # the installed disagreeable pair runs green in the new project
            p = subprocess.run([sys.executable, str(dest / "tools/eee/test_check_reading.py")], capture_output=True, text=True)
            assert p.returncode == 0, p.stdout + p.stderr


@pytest.mark.skipif(not (DUAL / "kit/herdr").is_dir(), reason="EEEMIAD-dual with kit/herdr not found next to EEEMIAD")
def test_herdr_without_claude_writes_no_claude_lock_and_plain_dual_has_no_reading_round():
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t) / "proj"
        assert _run(str(dest), "--herdr", "--harness", "codex,opencode", "--no-git").returncode == 0
        assert not (dest / ".claude").exists() and (dest / "eee/handoff/r1/01-reading-package.md").is_file()
        plain = Path(t) / "plain"
        assert _run(str(plain), "--dual", str(DUAL), "--no-git").returncode == 0
        assert (plain / "eee/handoff").is_dir() and not (plain / "eee/handoff/r1").exists()
        assert not (plain / ".claude/settings.json").exists()
        assert not re.search(r"^(transporte|transport):", (plain / "eee/state/STATE.md").read_text(encoding="utf-8"), re.M)


def test_herdr_refuses_a_dual_folder_without_the_herdr_kit():
    with tempfile.TemporaryDirectory() as t:
        fake = Path(t) / "dual"
        (fake / "kit/playbooks/pt").mkdir(parents=True)
        assert _run(str(Path(t) / "p"), "--herdr", "--dual", str(fake), "--no-git").returncode == 2
        assert not (Path(t) / "p").exists()

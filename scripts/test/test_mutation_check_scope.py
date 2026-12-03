"""
scripts/test/test_mutation_check_scope.py — on a pull request a mutation suite
runs when what it protects changes, and the suites that run are dealt across
parallel shards (.agent-rfc/designs/mutation-ci-fast.md, superseding
mutation-ci-scope.md).

A suite's triggers are the files its mutations edit, its tests, the repository
modules those tests import, a shared set, and any `watch` globs it adds. A base
the clone cannot use runs everything. The selection is read from real git
history, and the workflow wiring from the file CI runs.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import mutation_check as mc

ZEROS = "0" * 40
SELF_TEST = REPO / ".github" / "workflows" / "self-test.yml"


def _suite(name: str, path: str = "scripts/target.py", tests: tuple[str, ...] = ("scripts/test/test_t.py",),
           watch: tuple[str, ...] = ()) -> "mc.Suite":
    return mc.Suite(name=name, tests=tests, mutations=(mc.Mutation("m", path, "a", "b"),), watch=watch)


def _names(suites) -> list[str]:
    return [s.name for s in suites]


# ── What runs on a pull request ─────────────────────────────────────────────


def test_a_suite_is_skipped_when_none_of_its_files_changed():
    run, skipped = mc.select_suites((_suite("s"),), changed={"docs/UserManual.md"})
    assert run == [] and _names(s for s, _ in skipped) == ["s"]
    assert "none of its files changed" in skipped[0][1]


@pytest.mark.parametrize("changed", ["scripts/target.py", "scripts/test/test_t.py"])
def test_a_suite_runs_when_a_file_it_mutates_or_a_test_changed(changed):
    run, _ = mc.select_suites((_suite("s"),), changed={"README.md", changed})
    assert _names(run) == ["s"]


@pytest.mark.parametrize("shared", ["scripts/mutation_check.py", "scripts/test/conftest.py", "requirements.lock",
                                    "pytest.ini", ".github/workflows/self-test.yml"])
def test_a_shared_file_runs_every_suite(shared):
    run, skipped = mc.select_suites((_suite("a"), _suite("b", path="agentsmith/x.py")), changed={shared})
    assert _names(run) == ["a", "b"] and skipped == []


def test_a_watch_glob_still_runs_its_suite():
    run, _ = mc.select_suites((_suite("s", watch=(".github/scratch-tenants/*",)),),
                              changed={".github/scratch-tenants/apps/go/main.go"})
    assert _names(run) == ["s"]


def test_unknown_changes_run_everything():
    run, skipped = mc.select_suites((_suite("a"), _suite("b")), changed=None)
    assert _names(run) == ["a", "b"] and skipped == []


def test_a_module_a_test_imports_is_a_trigger():
    """Read from the test's syntax tree: a sibling helper, a script, a package
    module, and a hyphenated script loaded by name."""
    imported = mc.imported_by("scripts/test/test_scaffold_review.py")
    assert {"scripts/test/test_process_gate.py", "agentsmith/cli.py"} <= imported
    assert "scripts/generate-ide-config.py" in mc.imported_by("scripts/test/test_ci_package_managers.py")
    assert "scripts/security/runners/delegating.py" in mc.imported_by("scripts/test/test_security_vendored_install.py")


def test_every_suite_is_triggered_by_its_own_mutations_and_tests():
    """The guarantee the narrowing rests on, over the real catalogue."""
    import fnmatch

    for suite in mc.CATALOGUE:
        globs = mc.triggers(suite)
        for path in {m.path for m in suite.mutations} | set(suite.tests):
            assert any(fnmatch.fnmatchcase(path, glob) for glob in globs), f"{suite.name}: {path}"


# ── Shards ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("count", [1, 2, 4, 7])
def test_the_shards_cover_every_selected_suite_exactly_once(count):
    dealt = [s.name for i in range(1, count + 1) for s in mc.shard(mc.CATALOGUE, i, count)]
    assert sorted(dealt) == sorted(_names(mc.CATALOGUE))


def test_the_plan_is_the_same_on_every_shard_and_balanced():
    plans = [[_names(mc.shard(mc.CATALOGUE, i, 4)) for i in range(1, 5)] for _ in range(2)]
    assert plans[0] == plans[1]
    loads = [sum(mc.weight(s) for s in mc.shard(mc.CATALOGUE, i, 4)) for i in range(1, 5)]
    heaviest = max(mc.weight(s) for s in mc.CATALOGUE)
    assert max(loads) - min(loads) <= heaviest, loads


def test_every_measured_minute_names_a_suite():
    assert set(mc.MINUTES) <= set(_names(mc.CATALOGUE)), set(mc.MINUTES) - set(_names(mc.CATALOGUE))


@pytest.mark.parametrize("spec", ["0/4", "5/4", "1/0", "x", "1-4"])
def test_a_bad_shard_is_refused(spec):
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--shard", spec, "--list"],
                          capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 2 and "--shard" in done.stderr


def test_an_empty_shard_says_so_and_passes():
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--shard", "4/4",
                           "testing_double"], capture_output=True, text=True, check=False, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "shard 4/4: none" in done.stdout and "no suite ran" in done.stdout


# ── The workflow CI runs ────────────────────────────────────────────────────


def _self_test() -> dict:
    return yaml.safe_load(SELF_TEST.read_text(encoding="utf-8"))


def test_the_shards_ci_runs_are_the_ones_the_runner_deals():
    job = _self_test()["jobs"]["mutations"]
    shards = job["strategy"]["matrix"]["shard"]
    [step] = [s for s in job["steps"] if "mutation_check.py" in s.get("run", "")]
    assert shards == list(range(1, len(shards) + 1))
    assert f'if [ -n "$SHARD" ]; then args+=(--shard "$SHARD/{len(shards)}"); fi' in step["run"]
    assert job["strategy"]["fail-fast"] is False, "one failing shard must not hide the others"


def test_only_a_pull_request_is_narrowed():
    """`main`, the weekly run and a manual run test every suite."""
    workflow = _self_test()
    on = workflow[True] if True in workflow else workflow["on"]  # YAML 1.1 reads `on:` as true
    assert {"push", "pull_request", "schedule", "workflow_dispatch"} <= set(on)
    [step] = [s for s in workflow["jobs"]["mutations"]["steps"] if "mutation_check.py" in s.get("run", "")]
    assert step["env"]["BASE"] == "${{ github.event.pull_request.base.sha }}"
    assert 'if [ -n "$BASE" ]; then args+=(--changed-since "$BASE"); fi' in step["run"]


def test_each_shard_is_its_own_required_check_and_cannot_be_skipped():
    """`main` requires each "Curated mutations (shard N/4)" by name, beside "Python
    scripts/runtime/examples", which no longer waits for them (owner, 2026-11-27;
    .agent-rfc/designs/mutation-shards-required.md). GitHub counts a skipped job as a
    passing required check, so no job behind a required context carries a condition, waits on
    another job, or has its failure forgiven; every job in this workflow is behind one. The
    shard's step must also end in `mutation_check.py`'s own exit status (PR125-R2, R3)."""
    jobs = _self_test()["jobs"]
    for name, job in jobs.items():
        assert "if" not in job, f"job {name!r}: a skipped job reads as a passed required check"
        assert "needs" not in job, f"job {name!r}: a job that waits on a failed job is skipped, which reads as a pass"
        assert "continue-on-error" not in job, f"job {name!r}: a job whose failure is forgiven reports green"
    shards = jobs["mutations"]
    [step] = [s for s in shards["steps"] if "mutation_check.py" in s.get("run", "")]
    assert "if" not in step and "continue-on-error" not in step and "shell" not in step, \
        "the shard's check would report green without its mutations having run, or having passed"
    assert "defaults" not in shards and "defaults" not in _self_test(), "the step must run under the default `bash -e`"
    run = step["run"].strip()
    assert run.endswith('python3 scripts/mutation_check.py "${args[@]}"'), \
        "the shard's step must end with mutation_check.py, so its exit status is the step's"
    assert "||" not in run and "set +e" not in run, "a forgiven mutation run would report green"
    python = jobs["python"]
    assert python["name"] == "Python scripts/runtime/examples"
    assert not any("needs.mutations" in str(s) for s in python["steps"])
    assert not any("mutation_check.py" in s.get("run", "") for s in python["steps"])


@pytest.fixture()
def history(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *args],
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q", "-b", "main")
    (root / "a.txt").write_text("1")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    base = git("rev-parse", "HEAD")
    (root / "hooks").mkdir()
    (root / "hooks" / "post-checkout").write_text("x")
    git("add", "-A")
    git("commit", "-q", "-m", "two")
    return root, base


def test_the_changed_files_come_from_git(history):
    root, base = history
    assert mc.changed_files(base, cwd=root) == {"hooks/post-checkout"}
    assert mc.changed_files("HEAD", cwd=root) == set()


def test_uncommitted_and_new_files_count_as_changed(history):
    """Locally, the edit in progress is the change: skipping the suite that
    guards a file being edited because it is not committed yet would skip it
    exactly when it matters. In CI the tree is clean, so this adds nothing."""
    root, _ = history
    (root / "a.txt").write_text("edited")
    (root / "new.py").write_text("x = 1")
    assert mc.changed_files("HEAD", cwd=root) == {"a.txt", "new.py"}


@pytest.mark.parametrize("ref", ["", ZEROS, "1234567890abcdef1234567890abcdef12345678"])
def test_a_base_the_clone_cannot_use_means_unknown(history, ref):
    """A new branch (all zeros), no base at all, or a commit a force-push or a
    shallow checkout left out: the changes are unknown, not empty."""
    root, _ = history
    assert mc.changed_files(ref, cwd=root) is None


def test_the_cli_names_a_skipped_suite_and_does_not_count_it_as_caught(tmp_path):
    """Run from its own committed copy, so the answer does not depend on what
    this checkout has uncommitted — the harness is one of the watched files."""
    root = tmp_path / "harness"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "mutation_check.py").write_text((REPO / "scripts" / "mutation_check.py").read_text())
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "harness"]):
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *args], check=True)

    result = subprocess.run([sys.executable, str(root / "scripts" / "mutation_check.py"), "--changed-since", "HEAD",
                             "tenant_adopt"], cwd=root, capture_output=True, text=True, check=False, timeout=120)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "tenant_adopt" in result.stdout and "skipped" in result.stdout
    assert "all caught" not in result.stdout, "a suite that did not run is not a suite that caught everything"


def test_the_cli_says_why_it_ran_everything(tmp_path):
    result = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--changed-since", ZEROS,
                             "--list"], cwd=REPO, capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == 0
    assert "cannot tell what changed" in result.stdout


# ── A mutation is caught by its first failing test (mutation-first-failure.md) ──


def _toy_suite(tmp_path: Path, mutation: "mc.Mutation") -> "mc.Suite":
    """A target module and three tests, each of which records that it ran. Only
    the FIRST depends on the target's value, so a mutation of it is caught there."""
    (tmp_path / "target.py").write_text("VALUE = 1  # the value under test\n")
    ran = tmp_path / "ran.log"
    header = ("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n"
              f"LOG = pathlib.Path({str(ran)!r})\n")
    (tmp_path / "test_toy.py").write_text(
        header
        + "def test_the_value():\n    LOG.open('a').write('value\\n')\n    import target\n"
          "    assert target.VALUE == 1\n"
        + "".join(f"def test_other_{i}():\n    LOG.open('a').write('other\\n')\n" for i in range(3)))
    return mc.Suite(name="toy", tests=(str(tmp_path / "test_toy.py"),), mutations=(mutation,))


def _ran(tmp_path: Path) -> list[str]:
    log = tmp_path / "ran.log"
    return log.read_text().split() if log.exists() else []


def test_a_caught_mutation_stops_at_its_first_failing_test(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = _toy_suite(tmp_path, mc.Mutation("the value moves", "target.py", "VALUE = 1", "VALUE = 2"))

    problems = mc.run_suite(suite)

    assert problems == []
    # The baseline ran all four; the mutation run stopped at the first, which failed.
    assert _ran(tmp_path) == ["value", "other", "other", "other", "value"]
    assert (tmp_path / "target.py").read_text() == "VALUE = 1  # the value under test\n", "restored"


def test_a_surviving_mutation_still_runs_every_test(tmp_path, monkeypatch):
    """Stopping early must never hide a survivor: nothing fails, so nothing stops."""
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = _toy_suite(tmp_path, mc.Mutation("only the comment moves", "target.py", "# the value", "# a value"))

    problems = mc.run_suite(suite)

    assert len(problems) == 1 and "SURVIVED" in problems[0]
    assert _ran(tmp_path) == ["value", "other", "other", "other"] * 2


def test_a_baseline_runs_every_test_even_after_a_failure(tmp_path, monkeypatch):
    """A baseline that stopped at its first failure would hide the second."""
    calls = []
    monkeypatch.setattr(mc.subprocess, "run", lambda args, **kw: calls.append(args) or
                        subprocess.CompletedProcess(args, 1, "", "1 failed"))
    suite = mc.Suite(name="toy", tests=("t.py",),
                     mutations=(mc.Mutation("m", "scripts/mutation_check.py", "def main", "def main"),))

    problems = mc.run_suite(suite)

    assert "BASELINE ALREADY FAILING" in problems[0]
    assert "-x" not in calls[0]

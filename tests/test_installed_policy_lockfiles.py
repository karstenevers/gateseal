"""A team policy's npm lockfiles under locks/, through the installed command.

The team starts its policy with gateseal policy init, which writes the bundled
lockfiles, and publishes it from a local Git repository that the team URL
reaches through url.<base>.insteadOf. A repository adopts its typescript
capability, whose ESLint and Prettier come from npm.
"""

import hashlib
import json
import shutil

import pytest
from conftest import with_git_config
from installation import clone
from test_policy_authoring import TEAM, git, publish, started  # noqa: F401

LOCKFILE = "locks/prettier-3.10.1.package-lock.json"
OWNED = ".gateseal/prettier.package-lock.json"
STEP = "Run gateseal policy lock in the policy directory."
CLOSED = "http://127.0.0.1:9"
"""A proxy on a closed port, so any download fails at once."""


def reaching(installed, team):
    return with_git_config(
        installed.environment, {f"url.{team.as_uri()}.insteadOf": TEAM}
    )


def adopt(installed, consumer, team, tag, code=0):
    return installed.cli(
        consumer,
        "configure",
        "--capability",
        "typescript",
        "--policy",
        TEAM,
        "--policy-path",
        "policy",
        "--policy-tag",
        tag,
        code=code,
        env=reaching(installed, team),
    )


def remove_lockfile(policy):
    (policy / LOCKFILE).unlink()


def edit_lockfile(policy):
    path = policy / LOCKFILE
    path.write_bytes(path.read_bytes().replace(b"sha512-7", b"sha512-8"))


BROKEN = [
    pytest.param(
        remove_lockfile,
        "policy_lock_missing",
        f"The policy has no {LOCKFILE}, which policy.lock names.",
        id="missing",
    ),
    pytest.param(
        edit_lockfile,
        "policy_lock_edited",
        f"{LOCKFILE} is not the file whose SHA-256 policy.lock records; it was edited.",
        id="another SHA-256",
    ),
]


def test_a_policy_from_git_with_tools_from_npm_configures_and_checks_offline(
    installed,
    started,  # noqa: F811
    tmp_path,
):
    team = started.parent
    git(team, "init", "-q", "--initial-branch=main")
    publish(team, "v1")
    consumer = clone(tmp_path / "origin", tmp_path / "consumer")
    assert adopt(installed, consumer, team, "v1")["code"] == "configured"
    lockfile = (started / LOCKFILE).read_bytes()
    assert (consumer / OWNED).read_bytes() == lockfile
    policy_lock = json.loads((started / "policy.lock").read_bytes())
    recorded = policy_lock["components"]["prettier"]["versions"]["3.10.1"]
    lock = json.loads((consumer / "gateseal.lock").read_bytes())
    assert lock["outputs"][OWNED]["sha256"] == recorded["lockfile_sha256"]
    assert recorded["lockfile_sha256"] == hashlib.sha256(lockfile).hexdigest()
    shutil.rmtree(team)
    offline = reaching(installed, team) | {
        name: CLOSED for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY")
    }
    offline.pop("NO_PROXY", None)
    assert installed.cli(consumer, "check", env=offline)["code"] == "consistent"


@pytest.mark.parametrize(("change", "code", "message"), BROKEN)
def test_policy_check_refuses_a_lockfile_that_policy_lock_does_not_name(
    installed,
    started,  # noqa: F811
    change,
    code,
    message,
):
    change(started)
    refused = installed.cli(started, "policy", "check", str(started), code=2)
    assert (refused["code"], refused["next_steps"]) == (code, [STEP])
    assert refused["diagnostics"][0]["message"] == message


@pytest.mark.parametrize(("change", "code", "message"), BROKEN)
def test_configure_refuses_a_policy_from_git_with_such_a_lockfile(
    installed,
    started,  # noqa: F811
    tmp_path,
    change,
    code,
    message,
):
    team = started.parent
    git(team, "init", "-q", "--initial-branch=main")
    change(started)
    publish(team, "v1")
    consumer = clone(tmp_path / "origin", tmp_path / "consumer")
    refused = adopt(installed, consumer, team, "v1", code=2)
    assert (refused["code"], refused["next_steps"]) == (code, [STEP])
    assert refused["diagnostics"][0]["message"] == message
    assert not (consumer / "gateseal.lock").exists()

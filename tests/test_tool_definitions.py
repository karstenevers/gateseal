import hashlib
import json
import re
from importlib.resources import files

import pytest
from conftest import PIN
from gateseal.diagnostics import GatesealError
from gateseal.lock import compile_lock, compile_outputs
from gateseal.manifest import BundledSource, parse_manifest, render, resolve
from gateseal.policy import load_bundled_policy, load_policy_tree
from gateseal.tools import built_in_tools, load_definition
from gateseal.tools.model import Origin, Stage
from gateseal.validation import canonical

BETTERLEAKS_1_8 = (
    '\n[exceptions.betterleaks]\nversion = "1.8.0"\nreason = "r"\n'
    "review_by = 2026-12-31\n"
)
EXCLUDE = '\n[choices.hygiene]\nexclude = ["vendor", "docs/gen.d"]\n'
CI = '\n[ci]\nprovider = "github"\ndefault_branch = "main"\n'
WORKFLOW = ".github/workflows/gateseal.yml"
CONFIG = ".pre-commit-config.yaml"
RUFF = ".gateseal/ruff.toml"
PYRIGHT = ".gateseal/pyright.toml"
RULES = ".gateseal/betterleaks.toml"
ESLINT = ".gateseal/eslint.json"
LOADER = ".gateseal/eslint-loader.mjs"
SUPPRESSIONS = ".gateseal/eslint-suppressions.json"
PRETTIER = ".gateseal/prettier.toml"
IGNORE = ".gateseal/prettier-ignore.txt"
REPORT = ".gateseal/betterleaks-report.tmpl"
HISTORY_REPORT = ".gateseal/betterleaks-history-report.tmpl"
LEAKS_IGNORE = ".gateseal/betterleaks-ignore.txt"
SECRETS = {
    RULES: "7b2e3534592440322a9c5549125a3ce40a9bb38bc44ccc4da3f354b5a9360af0",
    REPORT: "e90202b5add329ed4cc8e507dacdda7bbdc9cb72b37aa717a8f31897bf53cdf9",
    HISTORY_REPORT: (
        "6a78914b3697c6e2a5baa53330b760938a191b367afc428947eb9ca4465c6aa6"
    ),
    LEAKS_IGNORE: ("2d7489f136e2aeb915731df6f820b73b18758293b74a2444876be3174789be95"),
}
PYTHON = {RUFF: "ffcf7d3c282f374519e8110da535fbde8e4d9dd0d81b7dad32db64a6979f8c2c"}
ALL = "6edbc51f7109342deb3f7caf0fca05e49f7dbf1c70171fddfe6c2ebbec439191"
TYPESCRIPT = {
    ESLINT: "c642ecb8698ae76341f650da43c99674e90d63db6e13373eed0cc32419f33e8b",
    LOADER: "b79a954988dfde9f92cff653c417800e52bbf25f887ee4c7239b39930c8fdb1a",
    PRETTIER: "8337e1afa204789e8ba2ee47068064308807817324f17f290ccd57d9be88109f",
    IGNORE: "28735de13e2a37c692c0ea43d0d241284612bc298da349e57964786e36b7d9b1",
    SUPPRESSIONS: "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356",
}

TYPED_LINT = {
    ".gateseal/eslint-typed.json": (
        "ab02a715fdb240e76455c2a9dd8bad1159fdbc01a5934ac0f7a56bcf1fe30e68"
    ),
    ".gateseal/eslint-typed-loader.mjs": (
        "0d9c9900c707cd709d3228a04da17c39c25c7e3aabc653cad9324f114f1d22bb"
    ),
    ".gateseal/eslint-typed-suppressions.json": TYPESCRIPT[SUPPRESSIONS],
}
"""The typed ESLint's outputs."""

GOLDEN = {
    ("hygiene",): {
        "gateseal.lock": (
            "46f3ce4f9e18f46b3cc093930de8a9507f49edf569cf485676193b5ca6734a05"
        ),
        CONFIG: "d3c97098ac6c4c3086836ea8e4a0de8cdd1515528fd6895f51117585dcd78ed8",
    },
    ("hygiene", CI): {
        "gateseal.lock": (
            "3dc0a85b2aba80a625b8b65256a343b320e06a3ca88cb8361ab2c6dc96cb9059"
        ),
        CONFIG: "d3c97098ac6c4c3086836ea8e4a0de8cdd1515528fd6895f51117585dcd78ed8",
        WORKFLOW: "27bed00993974a6eb1fb244f17561209344da0dc060fc162f51268e1b12d2822",
    },
    ("hygiene", "python"): {
        "gateseal.lock": (
            "cb14766100789c92328990fe19129e28d7666e2a54b88d4bff55af457e584b40"
        ),
        CONFIG: "84e67fe2286e172350c192e2b3b5cbb75a32dddf17a32b8e6b1b4ef1b204f2b3",
        **PYTHON,
    },
    ("hygiene", "secrets"): {
        "gateseal.lock": (
            "de20255ad2b17ebb2b0023c4abe7ce45190448f88a977a4f19fd0d28a9523a65"
        ),
        CONFIG: "aa5d210aa2393d3abf41be83d8b87154083adfb8efd51ac89ce2971d4842dbbf",
        **SECRETS,
    },
    ("hygiene", "secrets", BETTERLEAKS_1_8): {
        "gateseal.lock": (
            "7afffee03319d9885d876e6828de80de49feaffc2027c92d7d5de3bd5de13bff"
        ),
        CONFIG: "cd9a0baba99c67d2f576871f35c143f324e068f54c23c6db58c698bfaea8d330",
        **SECRETS,
    },
    ("hygiene", "python", "secrets"): {
        "gateseal.lock": (
            "c536b9b358f3e869c0bdb385eb3235765771aa5963c864472ede60baf052a23c"
        ),
        CONFIG: "dd75f352798f1b23f6ca4a775ac6668fe3e84730d46e53700b4aa6e837d946f7",
        **PYTHON,
        **SECRETS,
    },
    ("hygiene", "python", "secrets", BETTERLEAKS_1_8): {
        "gateseal.lock": (
            "b844070787979f3b308191309551f0b605d31c9fd40c436b4faafaa22ff92af6"
        ),
        CONFIG: "36ed413737d73945f5e579ed4409215cfafa83d8ef7e1e30adcfe1804afc999c",
        **PYTHON,
        **SECRETS,
    },
    ("hygiene", "python", "secrets", EXCLUDE): {
        "gateseal.lock": (
            "8684086b9cfabd881319587b66a2536ae64b83ed91badc07c57c9bff1e30083f"
        ),
        CONFIG: "025ea2dcb07d29971d15302a4c3255bf671f340ea11aed2b0eabf473665eadc6",
        **PYTHON,
        **SECRETS,
    },
    ("hygiene", "python", "python-types"): {
        "gateseal.lock": (
            "bd79f71be477473370511f47d6045ba71a0c130c4964edb88d593fdd2bf885d7"
        ),
        CONFIG: "dc68f8f33a4c8fd6468b0cf6f714c3571c45eb448c5d3744614ec235dc715b70",
        PYRIGHT: "e54cf168d05c0ce31ddcfb8ce904805d82e00a49db243f98ba7e23de2d312684",
        **PYTHON,
    },
    ("hygiene", "typescript"): {
        "gateseal.lock": (
            "cf24bccb5dd3bbd2d713dc52cf4e536225f2d14329712775a1d95107526ee8ae"
        ),
        CONFIG: "f5e0990e3f22b333c9cd582c28e6007229294d3ca0c7d47d0c44ced318963196",
        **TYPESCRIPT,
    },
    ("hygiene", "typescript", "typescript-types"): {
        "gateseal.lock": (
            "cb9a81b9ce74b94e20477dc9057b4e920d038b92b42bde9bab003f6ef5638c51"
        ),
        CONFIG: "1d76d11c22676c65a632c200c02a90e33189bc7e1feeace202af182b9528e314",
        **TYPESCRIPT,
    },
    (
        "hygiene",
        "typescript",
        "typescript-types",
        "typescript-audit",
        "typescript-unused",
    ): {
        "gateseal.lock": (
            "9f53ea25d687bbef2a3f121e6f1e2690dda3db9d9e98828cff8b9739429706bd"
        ),
        CONFIG: "06adaf7cf699092a8fa9808be23622db47d620fbae53bfa0645a000ff08e720a",
        ".gateseal/knip.toml": (
            "1532542f0473c9389fedad794667a0bcdf26d374902a05bba6bfd571929d79b7"
        ),
        ".gateseal/knip-loader.mjs": (
            "5a62b046ff3d09daaec693b7720f42384f031195cb29da70189a605bd1367226"
        ),
        ".gateseal/osv-scanner.toml": (
            "e729d669b14adac54a1d9c01264b344b0330a730252658cf6dbeb0d73f4c18df"
        ),
        **TYPESCRIPT,
    },
    ("hygiene", "typescript-vitest", "typescript-crap", "typescript-mutation"): {
        "gateseal.lock": (
            "6e6b4c1a5115b6f564715c3f5f853075d5fdbca6ab30e54b20cd80f3e531393e"
        ),
        CONFIG: ("af73a7c2224a5fb00c7b227ce5090f28022b48114d3d2e1915ca18aa975db0bd"),
        ".gateseal/crap-typescript.toml": (
            "b2718f8d5e1d285c75931f77eca1bb051e189ce1ded6c22e3b10fa72a000c311"
        ),
        ".gateseal/reports/.gitignore": (
            "240a3e0d37d2e86b614063f5347eb02d4f99ca6c254de6b82871ff8d95532a7d"
        ),
        ".gateseal/stryker-config.mjs": (
            "2b3310f843b98cbfbe60d8230ba9421f09a5eef6681f5063c781a4a7e0681255"
        ),
    },
    ("hygiene", "typescript-jest", "typescript-crap"): {
        "gateseal.lock": (
            "2f1f3d2fd2b383f5286f028396631da27209e66d02db86ccb9a06fdb8e99c590"
        ),
        CONFIG: ("1d16d7062993472cc8df8a60a93f6b1d2c69760b4d726e1d825003bfe515765c"),
        ".gateseal/crap-typescript.toml": (
            "b2718f8d5e1d285c75931f77eca1bb051e189ce1ded6c22e3b10fa72a000c311"
        ),
        ".gateseal/reports/.gitignore": (
            "240a3e0d37d2e86b614063f5347eb02d4f99ca6c254de6b82871ff8d95532a7d"
        ),
    },
    ("hygiene", "typescript", "typescript-typed-lint"): {
        "gateseal.lock": (
            "d20501846651b4236135e7a2b75e10e6fdfdc9a49e63327bea6b92b98740d563"
        ),
        CONFIG: "623120c1efacf9301984e39ee23927ab57e3ea2fcbf1874b26941c7e49a3dff0",
        **TYPESCRIPT,
        **TYPED_LINT,
    },
}


@pytest.mark.parametrize(
    "selection",
    list(GOLDEN),
    ids=[
        "hygiene",
        "hygiene with a github workflow",
        "python",
        "secrets",
        "secrets with betterleaks 1.8.0",
        "all",
        "all with betterleaks 1.8.0",
        "all with an exclude choice",
        "python with types",
        "typescript",
        "typescript with types",
        "typescript with every check",
        "typescript tests with vitest",
        "typescript tests with jest",
        "typescript with typed lint",
    ],
)
def test_bundled_selections_compile_to_the_reviewed_release_bytes(selection):
    """The Lock and every owned output of each bundled selection keep their bytes.

    The Lock records each output's digest, so its own digest covers them all;
    the outputs are named too, so a failure says which one changed.
    """
    policy = load_bundled_policy()
    source = BundledSource(policy.release)
    capabilities = tuple(item for item in selection if not item.startswith("\n"))
    extra = "".join(item for item in selection if item.startswith("\n"))
    manifest = render(capabilities, source) + extra.encode()
    chosen = resolve(parse_manifest(manifest), policy)
    lock = compile_lock(manifest, source, policy, PIN, chosen)
    digests = {name: entry["sha256"] for name, entry in lock["outputs"].items()}
    digests["gateseal.lock"] = hashlib.sha256(canonical(lock)).hexdigest()
    assert digests == GOLDEN[selection]


def bundled_before(root, capability):
    """Return the bundled policy as it was before it offered capability.

    Every capability after it in policy.toml goes too, with its tools' records.
    """
    for asset in load_bundled_policy().assets:
        (root / asset.path).parent.mkdir(parents=True, exist_ok=True)
        (root / asset.path).write_bytes(asset.content)
    path = root / "policy.toml"
    kept, dropped = path.read_text().split(f"\n# {capability}")
    path.write_text(kept)
    locked = json.loads((root / "policy.lock").read_bytes())
    table = re.compile(r"^\[capabilities\.[a-z-]+\.tools\.([a-z-]+)\]$", re.M)
    for tool in table.findall(dropped):
        del locked["components"][tool]
    configuration = re.compile(r'^configuration = "(.+)"$', re.M)
    for rules in configuration.findall(dropped):
        (root / rules).unlink()
    (root / "policy.lock").write_bytes(canonical(locked))
    return load_policy_tree(root)


@pytest.mark.parametrize(
    ("added", "selection"),
    [
        ("typescript-types", ("hygiene", "typescript")),
        ("typescript-types", ("hygiene", "python")),
        ("typescript-audit", ("hygiene", "typescript", "typescript-types")),
        ("typescript-vitest", ("hygiene", "typescript", "typescript-types")),
        ("typescript-typed-lint", ("hygiene", "typescript", "typescript-types")),
    ],
    ids=[
        "typescript",
        "python",
        "before typescript-audit",
        "before typescript-vitest",
        "before typescript-typed-lint",
    ],
)
def test_a_selection_without_a_new_capability_changes_only_in_the_policy_digest(
    tmp_path, added, selection
):
    def compiled(policy):
        source = BundledSource(policy.release)
        manifest = render(selection, source)
        chosen = resolve(parse_manifest(manifest), policy)
        lock = compile_lock(manifest, source, policy, PIN, chosen)
        return lock, compile_outputs(chosen, PIN, source)

    bundled, earlier = load_bundled_policy(), bundled_before(tmp_path, added)
    assert added not in earlier.capabilities
    (lock, outputs), (earlier_lock, earlier_outputs) = map(compiled, (bundled, earlier))
    assert outputs == earlier_outputs
    assert lock["policy"] == earlier_lock["policy"] | {"digest": bundled.content_digest}
    assert bundled.content_digest != earlier.content_digest
    fingerprint = ("policy", "inputs_fingerprint")
    assert {k: v for k, v in lock.items() if k not in fingerprint} == {
        k: v for k, v in earlier_lock.items() if k not in fingerprint
    }


def definition(name):
    return files("gateseal").joinpath("data", "tools", f"{name}.tool.toml").read_text()


def refused(name, old, new):
    text = definition(name)
    assert old in text
    with pytest.raises(GatesealError) as failure:
        load_definition(name, text.replace(old, new, 1).encode(), Origin.BUILT_IN)
    return failure.value


def test_built_in_tools_name_only_owned_files():
    ruff, betterleaks = built_in_tools()["ruff"], built_in_tools()["betterleaks"]
    assert ruff.hooks["ruff-format"].args == ("--config", RUFF, "--")
    assert betterleaks.owned == (RULES, REPORT, HISTORY_REPORT, LEAKS_IGNORE)
    assert betterleaks.files[LEAKS_IGNORE].startswith(b"# ")
    assert betterleaks.files[LEAKS_IGNORE].count(b"\n") == 1
    args = betterleaks.hooks["betterleaks"].args
    assert args[args.index("--report-template") + 1] == REPORT
    for scan in (args, betterleaks.history):
        assert scan[scan.index("--gitleaks-ignore-path") + 1] == LEAKS_IGNORE


@pytest.mark.parametrize(
    ("selection", "written"),
    [(("hygiene", "secrets"), True), (("hygiene", "python", "python-types"), False)],
    ids=["betterleaks", "no betterleaks"],
)
def test_only_a_selection_with_betterleaks_gets_its_ignore_file(selection, written):
    policy = load_bundled_policy()
    source = BundledSource(policy.release)
    manifest = render(selection, source)
    chosen = resolve(parse_manifest(manifest), policy)
    lock = compile_lock(manifest, source, policy, PIN, chosen)
    assert (LEAKS_IGNORE in lock["outputs"]) is written
    assert (LEAKS_IGNORE in compile_outputs(chosen, PIN, source)) is written


def test_built_in_npm_tools_name_only_owned_files():
    eslint, prettier = built_in_tools()["eslint"], built_in_tools()["prettier"]
    assert eslint.owned == (ESLINT, LOADER, SUPPRESSIONS)
    assert eslint.files[SUPPRESSIONS] == b"{}\n"
    assert eslint.hooks["eslint"].args == (
        "--config",
        LOADER,
        "--suppressions-location",
        SUPPRESSIONS,
        "--no-warn-ignored",
        "--fix",
        "--",
    )
    assert prettier.owned == (PRETTIER, IGNORE)
    assert prettier.files[IGNORE].startswith(b"# ")
    assert prettier.files[IGNORE].count(b"\n") == 1
    assert prettier.hooks["prettier"].args[:2] == ("--config", PRETTIER)
    assert "--ignore-path" in prettier.hooks["prettier"].args
    assert IGNORE in prettier.hooks["prettier"].args
    assert prettier.hooks["prettier"].args[-1] == "--"
    assert eslint.files[LOADER].startswith(
        b"// gateseal owns this file; gateseal configure writes it.\n"
    )


def test_the_typed_eslint_checks_the_whole_project_at_a_push():
    policy = load_bundled_policy()
    source = BundledSource(policy.release)
    manifest = render(("hygiene", "typescript", "typescript-typed-lint"), source)
    chosen = resolve(parse_manifest(manifest), policy)
    config = json.loads(compile_outputs(chosen, PIN, source)[CONFIG])
    hooks = {
        hook.get("alias", hook["id"]): hook
        for repo in config["repos"]
        for hook in repo["hooks"]
    }
    assert list(hooks).index("gateseal-node-packages") < list(hooks).index(
        "eslint-typed"
    )
    entry = hooks["eslint-typed"]
    assert {key: entry[key] for key in ("name", "stages", "pass_filenames")} == {
        "name": "eslint with types",
        "stages": ["pre-push", "manual"],
        "pass_filenames": False,
    }
    assert entry["always_run"] is True
    assert entry["args"] == [
        "eslint-typed",
        "eslint",
        "--config",
        ".gateseal/eslint-typed-loader.mjs",
        "--suppressions-location",
        ".gateseal/eslint-typed-suppressions.json",
        ".",
    ]


def test_the_dependency_checks_read_only_the_policy_s_settings():
    knip, audit = built_in_tools()["knip"], built_in_tools()["osv-scanner"]
    assert knip.owned == (".gateseal/knip.toml", ".gateseal/knip-loader.mjs")
    assert knip.hooks["knip"].args[:2] == ("--config", ".gateseal/knip-loader.mjs")
    assert audit.owned == (".gateseal/osv-scanner.toml",)
    args = audit.hooks["osv-scanner"].args
    assert args[args.index("--config") + 1] == ".gateseal/osv-scanner.toml"
    assert audit.stages == frozenset({Stage.CI})


def allowed(program):
    return {program[i + 1] for i, word in enumerate(program) if word == "--allow-env"}


def test_only_a_tool_that_asks_a_service_gets_the_proxy_in_each_start():
    """A hook and a history scan, which names its own variables, start it alike."""
    tools = load_bundled_policy().tools
    network = {"HTTPS_PROXY", "https_proxy", "NO_PROXY", "SSL_CERT_FILE"}
    audit, scan = tools["osv-scanner"], ("GIT_NO_LAZY_FETCH",)
    assert network <= allowed(audit.program())
    assert network | set(scan) <= allowed(audit.program(scan))
    assert allowed(tools["betterleaks"].program(scan)) == set(scan)


@pytest.mark.parametrize(
    "name,old,new",
    [
        ("ruff", '"pre-commit-repository"', '"project-environment"\nlock = "uv.lock"'),
        ("ruff", '["commit", "run", "ci"]', '["commit", "run", "ci", "push"]'),
        ("ruff", '["commit", "run", "ci"]', '["commit", "run"]'),
        ("ruff", 'scope = "files"', 'scope = "workspace"'),
        ("ruff", 'output = "plain"', 'output = "sarif"'),
        ("ruff", 'format = "toml"', 'format = "yaml"'),
        ("betterleaks", 'linux-x64 = "linux_x64', 'plan9-mips = "plan9'),
    ],
    ids=["kind", "stage", "fewer stages", "scope", "output", "format", "platform"],
)
def test_values_this_compiler_lacks_need_a_newer_compiler(name, old, new):
    failure = refused(name, old, new)
    assert failure.code == "unsupported_tool_definition"
    assert failure.next_step == (
        "Use a gateseal compiler that implements this tool definition."
    )


@pytest.mark.parametrize(
    "name,old,new",
    [
        (
            "ruff",
            '"--config", "{configuration}", "--fix"',
            '"--config={configuration}"',
        ),
        ("ruff", '"--config", "{configuration}", "--fix"', '"--config", "{report}"'),
        ("ruff", '"--config", "{configuration}", "--fix"', '"--config", "{config"'),
        ("ruff", '[configuration]\nformat = "toml"\n', ""),
        ("betterleaks", 'name = "betterleaks"', 'name = "../betterleaks"'),
        ("ruff", 'scope = "files"', 'scope = "files"\nentry = "ruff check"'),
        ("ruff", '"https://github.com/astral', '"http://github.com/astral'),
        ("ruff", 'tag = "v{version}"', 'tag = "v0.17.1"'),
        ("ruff", 'name = "ruff format"', 'name = "ruff check"'),
        (
            "betterleaks",
            '[executable]\nname = "betterleaks"\ncheck_at_commit = true\n',
            "",
        ),
        ("betterleaks", "check_at_commit = true", 'check_at_commit = "yes"'),
        ("osv-scanner", "network = true", 'network = "yes"'),
        ("ruff", 'scope = "files"', 'scope = "files"\n[executable]\nname = "ruff"'),
        ("betterleaks", '_{version}_{platform}"', '_{version}.tar.gz"'),
        ("betterleaks", '"betterleaks_{version}', '"../{version}'),
        ("betterleaks", "extension = ", 'extension = "tmpl"\npath = "/etc/x"\n#'),
    ],
    ids=[
        "joined placeholder",
        "unknown placeholder",
        "stray brace",
        "configuration placeholder without configuration",
        "executable path",
        "command field",
        "http repository",
        "tag without version",
        "hook name twice",
        "release binary without executable",
        "check at commit that is no boolean",
        "network that is no boolean",
        "pre-commit repository with an executable",
        "archive without platform",
        "archive path",
        "file path",
    ],
)
def test_definitions_cannot_name_programs_or_files_gateseal_does_not_own(
    name, old, new
):
    assert refused(name, old, new).code == "invalid_field"


SINCE = "[choices.target_version.since]\n"
OTHER_CHOICE = '[choices.other]\nkey = "target-version"\nsince = { py39 = "0.1.0" }\n\n'


@pytest.mark.parametrize(
    "name,old,new",
    [
        (
            "ruff",
            "[choices.target_version]",
            "[choices.Target]\n[choices.target_version]",
        ),
        ("ruff", 'key = "target-version"', 'key = "target_version"'),
        ("ruff", 'key = "target-version"', 'key = "target-version"\ndefault = "py39"'),
        ("ruff", 'py39 = "0.1.0"', 'py39 = "0.1"'),
        ("ruff", 'py39 = "0.1.0"', '"py3.9" = "0.1.0"'),
        ("ruff", 'py39 = "0.1.0"', 'py39 = ["0.1.0"]'),
        ("ruff", "[choices.target_version]", OTHER_CHOICE + "[choices.target_version]"),
        (
            "pre-commit-hooks",
            "[source]",
            '[choices.mode]\nkey = "mode"\nsince = { fast = "1.0.0" }\n\n[source]',
        ),
    ],
    ids=[
        "name",
        "key",
        "extra field",
        "unstable release",
        "value",
        "release list",
        "key twice",
        "without configuration",
    ],
)
def test_definition_choices_are_validated(name, old, new):
    assert refused(name, old, new).code == "invalid_field"


def test_a_definition_choice_needs_an_accepted_value():
    text = re.sub(r'(?m)^py[0-9]+ = "[0-9.]+"\n', "", definition("ruff"))
    assert SINCE + "\n" in text
    with pytest.raises(GatesealError) as failure:
        load_definition("ruff", text.encode(), Origin.BUILT_IN)
    assert failure.value.code == "invalid_field"

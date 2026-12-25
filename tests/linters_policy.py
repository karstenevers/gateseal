"""The linters that docs/add-a-tool.md publishes for scripts and workflows.

The how-to's definitions and policy tables are the files these helpers write
into a copy of the bundled policy, so the example a team copies is the one the
tests run.
"""

import json

from doc_examples import example
from gateseal.validation import canonical

REVISIONS = {
    "shellcheck": ("0.12.0", "8dc88d495a00d8777322d609d3bbeb32fe16bfda"),
    "shfmt": ("4.3.0", "245d700036f97a6e7f8710b992e6c7c92f7a8124"),
    "hadolint": ("2.17.0", "f20b0ce524894ab7e0a90cbe4ffe6f3b259eb751"),
    "actionlint": ("1.7.12", "805f85e558841bf4d852335e036b33d2b26be1cc"),
}
"""Each tool's pin, and the commit that its release tag names."""


def components():
    """Return the facts that gateseal policy lock records for the linters."""
    return {
        name: {"versions": {version: {"revision": revision}}}
        for name, (version, revision) in REVISIONS.items()
    }


def add_linters(data, locked=True):
    """Add the how-to's linters to the bundled policy copy in data.

    locked writes the facts gateseal policy lock records, so no test needs
    upstream to load the policy.
    """
    (data / "tools").mkdir(exist_ok=True)
    for name in REVISIONS:
        definition = example("add-a-tool.md", f"policy file: tools/{name}.toml")
        (data / f"tools/{name}.toml").write_text(definition)
    with (data / "policy.toml").open("a") as policy:
        policy.write("\n" + example("add-a-tool.md", "policy tables: linters"))
    if locked:
        lock = json.loads((data / "policy.lock").read_bytes())
        lock["components"].update(components())
        (data / "policy.lock").write_bytes(canonical(lock))

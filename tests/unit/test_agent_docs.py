"""Agent-facing docs must not rot: a stale map or a dead path costs every future agent tokens and trust."""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _codemap():
    spec = importlib.util.spec_from_file_location("codemap", ROOT / "scripts" / "agent" / "codemap.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    block = text.split("---\n", 2)[1]
    return dict(line.split(":", 1) for line in block.strip().splitlines() if ":" in line)


def test_codemap_is_fresh():
    expected = _codemap().render()
    current = (ROOT / "docs" / "agents" / "CODEMAP.md").read_text(encoding="utf-8")
    assert current == expected, "run: python3 scripts/agent/codemap.py"


def test_paths_and_links_in_agents_md_exist():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)#]+)\)", text)
    roots = {d.name for d in ROOT.iterdir() if d.is_dir()} | {d.name for d in (ROOT / "packages").iterdir()}
    paths = [
        p
        for p in re.findall(r"`([A-Za-z0-9_./-]+/[A-Za-z0-9_.-]+)`", text)
        if p.split("/", 1)[0] in roots and "*" not in p  # skips model ids such as qwen/...
    ]
    missing = []
    for p in {*links, *paths}:
        candidates = [ROOT / p, ROOT / "packages" / p]
        if not any(c.exists() for c in candidates):
            missing.append(p)
    assert missing == []


def test_skills_are_well_formed_and_listed():
    skills_dir = ROOT / ".cursor" / "skills"
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    names = []
    for skill in sorted(skills_dir.glob("*/SKILL.md")):
        meta = _frontmatter(skill)
        name = meta["name"].strip()
        assert name == skill.parent.name
        assert re.fullmatch(r"[a-z0-9-]{1,64}", name)
        assert 0 < len(meta["description"].strip()) <= 1024
        assert len(skill.read_text(encoding="utf-8").splitlines()) < 500
        names.append(name)
    assert names, "no skills found"
    assert all(f"`{n}`" in agents for n in names), "list every skill in AGENTS.md"


def test_rules_have_scope():
    for rule in sorted((ROOT / ".cursor" / "rules").glob("*.mdc")):
        meta = _frontmatter(rule)
        assert meta.get("description", "").strip(), rule
        assert meta.get("globs", "").strip() or meta.get("alwaysApply", "").strip() == "true", rule
        assert len(rule.read_text(encoding="utf-8").splitlines()) <= 60, f"{rule.name}: keep rules short"

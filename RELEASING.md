# Releasing

How a version of Freedive gets to PyPI, GitHub Releases and the website.

## One-time setup (owner)

1. **PyPI trusted publisher.** On pypi.org, go to Your account → Publishing → Add a pending publisher. Use these values: project `freedive`, owner `shen947`, repository `Freedive`, workflow `release.yml`, environment `pypi`.
2. **GitHub environment.** In the repo, go to Settings → Environments → New environment and name it `pypi`. You can add yourself as a required reviewer so that every publish waits for your click.
3. **Website.** In the repo, go to Settings → Pages and set Source to GitHub Actions. The site then deploys from `docs/` on every push.

## Before every release

- [ ] CI is green on `main`, including `windows-real` (it runs the real smoke test on Windows)
- [ ] `pytest -q` and `ruff check .` pass locally
- [ ] Version is bumped in `pyproject.toml` and `freedive/__init__.py`
- [ ] `CHANGELOG.md` has a `## X.Y.Z (date)` section. The release notes are taken from it
- [ ] README, SECURITY.md, PRIVACY.md and `docs/index.html` match what the code does
- [ ] If phrases changed: `python scripts/site/build_data.py` (a test fails otherwise)
- [ ] `python -m build && twine check dist/*` passes, and a clean venv can install the wheel and run `freedive --version`
- [ ] Someone who did not write the change has read every change to `safety.py`, `llm.py` and `executor.py`

## Release

```bash
git tag v0.2.0
git push origin v0.2.0
```

`release.yml` builds the package, publishes it to PyPI, then creates the GitHub Release with the wheel and the changelog notes.

## After

- [ ] `pip install freedive==X.Y.Z` works in a fresh venv
- [ ] Switch the README and website install line to `pip install "freedive[windows,voice]"` once the first PyPI release exists
- [ ] Post the release on LinkedIn and pin it in Discussions

## If something is wrong

PyPI never lets you reuse a version number. Yank the bad release on pypi.org (people who pinned it can still install it, nobody gets it by default), fix the problem, and release X.Y.Z+1. On GitHub, mark the release as a pre-release or delete it.

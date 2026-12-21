# edu-venue-radar

Digital Education Venue Radar: a public, neutral list of conferences with their calls and deadlines. It holds venues only, no evaluations, project fit or notes about who uses it. Projects that use the radar refer to series by `id` from their own side; this repo does not point back to them.

`registry.yaml` is the truth. Crawler findings are hints; enter a deadline only after checking it on the official page. Run `poetry run pytest` and `poetry run ruff check .` before committing.

Dependabot PRs for `/.github` (Poetry for the CI) always fail: Dependabot recompiles `ci-requirements.txt` for a newer Python and drops the backports Python 3.11 needs. Close them and regenerate with the command in the file's header instead; to take a release younger than two weeks, add `--exclude-newer-package poetry=<its upload time>`. Test with a current pip, as setup-python ships one; pip 23 rejects the pbs-installer extras.

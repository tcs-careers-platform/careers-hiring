# careers-hiring

Transactional authority for recruitment.

Profiles, openings, intake and pipeline commands are separate modules. Drive registration and submission, booking and stage changes, seat allocation and offer issuance share local transactions. Only this service opens its database. The authenticated inbox deduplicates support notifications by event ID. Document extraction runs in a short-lived subprocess with a restricted environment and CPU and memory limits. It is not a production document sandbox.

## Local development

Use Python 3.12. The following commands run from this repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
make test
make contract
```

The Docker build context is this directory only. Run `docker build -t careers-hiring:dev .` for an isolated build. To run with other locally released images use `make dev SERVICE=hiring` in careers-platform. Use the same version of the contracts across development and CI. The provider contract lives in contracts/openapi.json. Run make contract after a deliberate interface change, review compatibility, then run make test. Supply environment variables through the runner. Do not use placeholder values as keys.

Owner group — recruitment. Review changes through a pull request with a passing test and build. Update CODEOWNERS with actual team handles before enabling hosted review rules. Keep synthetic test data separate from real applicant information.

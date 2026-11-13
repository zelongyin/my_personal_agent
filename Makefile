# pa — common commands (BRIEF §13)
UV ?= uv
PY  = $(UV) run python
DB  = data/pa.sqlite

.PHONY: setup doctor run site serve test report worker backup update-check lint install-units

setup:            ## uv sync, create DB, diff .env against .env.example
	$(UV) sync
	mkdir -p data
	$(PY) -m core.db init
	@test -f .env || echo "!! .env missing: cp config/.env.example .env && chmod 600 .env"
	@test -f .env && $(PY) -m core.config check || true

doctor:           ## what is configured, what is missing, what ran last (read-only)
	$(PY) -m core.doctor

run:              ## digest pipeline: fetch → rank → build → notify   (DRY=1: no LLM, mocks)
	$(PY) -m apps.digest.run $(if $(DRY),--dry,)

site:             ## rebuild private + public static sites only
	$(PY) -m core.web.build

serve:            ## dev: 8080 (static) + 8081 (api) on 127.0.0.1
	$(PY) -m core.web.serve

test:             ## pytest
	$(UV) run pytest

lint:
	$(UV) run ruff check .

report:           ## last 7 runs: counts, tokens, cost
	$(PY) -m core.db report

worker:           ## run the jobs worker in the foreground (dev; ONCE=1 runs at most one job)
	$(PY) -m core.jobs.worker $(if $(ONCE),--once,)

backup:           ## restic now
	bash ops/backup.sh

update-check:     ## list upgradable deps/skills; do nothing
	$(UV) lock --upgrade --dry-run 2>&1 | sed -n '1,60p'
	@echo "skills: pinned in skills-lock.md; compare each commit with upstream by hand"

install-units:    ## copy ops/systemd/*.{service,timer} into /etc/systemd/system (owner approval required)
	sudo cp ops/systemd/*.service ops/systemd/*.timer /etc/systemd/system/
	sudo systemctl daemon-reload
	sudo systemctl enable --now pa-static.service pa-api.service digest.timer digest-retry.timer markets.timer markets-intraday.timer mailbox.timer briefing.timer diary.timer construction.timer calendar.timer worker.service
	systemctl list-timers digest.timer digest-retry.timer markets.timer markets-intraday.timer mailbox.timer briefing.timer diary.timer construction.timer calendar.timer --no-pager

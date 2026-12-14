UV ?= $(shell command -v uv || echo $(HOME)/.local/bin/uv)
NODE = docker run --rm -v $(CURDIR)/frontend:/app -v jobhunter_front_nm:/app/node_modules -w /app node:22-alpine sh -c

.PHONY: up down logs migrate check check-back check-front collect discover
up:        ; docker compose -f deploy/docker-compose.yml up -d --build
down:      ; docker compose -f deploy/docker-compose.yml down
logs:      ; docker compose -f deploy/docker-compose.yml logs -f
migrate:   ; cd backend && $(UV) run alembic upgrade head
check: check-back check-front
check-back:
	docker compose -f deploy/docker-compose.yml up -d --wait db
	cd backend && $(UV) run ruff check . && $(UV) run ruff format --check . && $(UV) run pytest -q
check-front:
	$(NODE) "npm ci --silent && npm run lint && npm test && npm run build"
collect:   ; cd backend && $(UV) run jobhunter collect all
discover:  ; cd backend && $(UV) run jobhunter discover --seed

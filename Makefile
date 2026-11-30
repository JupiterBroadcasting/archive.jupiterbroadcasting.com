.DEFAULT_GOAL := help
.PHONY: help setup theme dev-build tests-build dev dev-theme dev-metrics tests deploy-prod

THEME_DIR ?= ../jb-hugo-theme
THEME_REPO := https://github.com/JupiterBroadcasting/jb-hugo-theme.git
THEME_MODULE := github.com/JupiterBroadcasting/jb-hugo-theme

HUGO_RUN = docker run --rm -it -v "$(CURDIR)":/app -w /app -p $${HOST_IP:-127.0.0.1}:1313:1313
SERVE := serve -D --bind 0.0.0.0
# --disableFastRender renders every page, which the tests need when they run in parallel against this server
DEV_SERVE := $(SERVE) --disableFastRender

help: ## Show this help
	@echo "Jupiter Broadcasting Archive: https://github.com/JupiterBroadcasting/archive.jupiterbroadcasting.com"
	@echo
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: theme dev-build tests-build ## Set up the environment: clone the theme if missing, build the containers

theme: ## Clone jb-hugo-theme into THEME_DIR if it is not there (an existing checkout is left alone)
	@test -f "$(THEME_DIR)/go.mod" || git clone $(THEME_REPO) "$(THEME_DIR)"

dev-build: ## Build the Hugo development container
	docker build --rm -f Dockerfile.dev -t jb_hugo:latest .

tests-build: ## Build the test container
	docker build --rm -f Dockerfile.tests -t jb_tests:latest .

dev: dev-build ## Serve with hot reload, using the theme pinned in go.mod
	$(HUGO_RUN) jb_hugo:latest $(DEV_SERVE)

dev-theme: theme dev-build ## Like dev, using the local theme checkout in THEME_DIR
	$(HUGO_RUN) -v "$(abspath $(THEME_DIR))":/theme -e HUGO_MODULE_REPLACEMENTS="$(THEME_MODULE) -> /theme" jb_hugo:latest $(DEV_SERVE)

dev-metrics: dev-build ## Serve with Hugo template metrics
	$(HUGO_RUN) jb_hugo:latest $(SERVE) --templateMetrics --templateMetricsHints

tests: tests-build ## Run the test suite (start `make dev` first)
	rm -rf screenshots
	docker run --rm --net=host --user "$$(id -u):$$(id -g)" -v "$(CURDIR)":/app -w /app jb_tests:latest

deploy-prod: ## Deploy everything to production
	docker build -t jb-archive .
	docker compose -f ~/docker-compose.yml up -d --force-recreate jb-archive
	# docker-compose.yml located on the production host, not within this repo.
	docker image prune -af

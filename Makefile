# ICS 4104 Assignment 1 — Load Balancer
# Common commands wrapped as Make targets so nobody has to remember flags.

# ---- Configuration ----
LB_URL       ?= http://localhost:5000
N_REQUESTS   ?= 10000
CONCURRENCY  ?= 200
RESULTS_DIR  ?= analysis/results

# Detect if we're in a venv; if not, use system python3
PY ?= python3

# ---- Meta ----
.DEFAULT_GOAL := help
.PHONY: help build build-server build-lb network up down clean logs \
        analysis analysis-a1 analysis-a2 analysis-a3 analysis-a4 test

help:  ## Show this help
	@echo "Load Balancer — common targets"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Configurable variables (override with VAR=value):"
	@echo "  LB_URL       = $(LB_URL)"
	@echo "  N_REQUESTS   = $(N_REQUESTS)"
	@echo "  CONCURRENCY  = $(CONCURRENCY)"
	@echo "  RESULTS_DIR  = $(RESULTS_DIR)"

# ---- Build ----
build: build-server build-lb  ## Build both Docker images

build-server:  ## Build the lb-server image (Task 1)
	docker build -t lb-server:latest ./server

build-lb:  ## Build the lb-loadbalancer image (Task 3)
	docker build -t lb-loadbalancer:latest ./loadbalancer

# ---- Lifecycle ----
network:  ## Create the net1 network (idempotent)
	@docker network inspect net1 >/dev/null 2>&1 || docker network create net1

up: build network  ## Build, ensure network, start the LB stack
	docker compose up -d
	@echo "Waiting for LB startup grace + heartbeat..."
	@sleep 6
	@echo ""
	@echo "Current state:"
	@docker compose ps
	@echo ""
	@echo "Managed servers:"
	@docker ps --filter label=lb-managed=true --format 'table {{.Names}}\t{{.Status}}'
	@echo ""
	@echo "LB URL: $(LB_URL)"

down:  ## Stop the LB and clean up all managed server containers
	@echo "Stopping compose services..."
	-docker compose down
	@echo "Cleaning up lb-managed containers..."
	@docker ps -a --filter label=lb-managed=true --format '{{.Names}}' | xargs -r docker rm -f
	@echo "Done."

clean: down  ## Stop everything AND remove images + results
	-docker rmi lb-loadbalancer:latest lb-server:latest 2>/dev/null
	-docker network rm net1 2>/dev/null
	rm -rf $(RESULTS_DIR)/*.csv $(RESULTS_DIR)/*.png $(RESULTS_DIR)/*.json
	@echo "Full clean complete."

logs:  ## Follow the LB's logs (Ctrl+C to detach)
	docker compose logs -f lb

# ---- Analysis (Task 4) ----
analysis: analysis-a1 analysis-a2 analysis-a3 analysis-a4  ## Run every experiment

analysis-a1:  ## A-1: distribution with N=3
	cd analysis && $(PY) run_experiments.py --experiment a1 \
	    --lb-url $(LB_URL) --n-requests $(N_REQUESTS) \
	    --concurrency $(CONCURRENCY) --results-dir results

analysis-a2:  ## A-2: average load vs N (2..6)
	cd analysis && $(PY) run_experiments.py --experiment a2 \
	    --lb-url $(LB_URL) --n-requests $(N_REQUESTS) \
	    --concurrency $(CONCURRENCY) --results-dir results

analysis-a3:  ## A-3: failure and recovery test
	cd analysis && $(PY) run_experiments.py --experiment a3 \
	    --lb-url $(LB_URL) --n-requests $(N_REQUESTS) \
	    --concurrency $(CONCURRENCY) --results-dir results

analysis-a4:  ## A-4: modified hash functions (restarts LB with HASH_VERSION=v2)
	@echo ">>> Restarting LB with HASH_VERSION=v2 for A-4"
	$(MAKE) down
	HASH_VERSION=v2 $(MAKE) up
	cd analysis && $(PY) run_experiments.py --experiment a4 \
	    --lb-url $(LB_URL) --n-requests $(N_REQUESTS) \
	    --concurrency $(CONCURRENCY) --results-dir results
	@echo ">>> Restoring v1 for subsequent experiments"
	$(MAKE) down
	$(MAKE) up

# ---- Testing ----
test:  ## Run unit tests (hashing) — assumes venv is active
	cd hashing && $(PY) -m pytest -v

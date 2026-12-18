PYTHON ?= python
TASKS := $(PYTHON) scripts/tasks.py

.PHONY: install run test lint format typecheck compile smoke load check

install:
	$(TASKS) install

run:
	$(TASKS) run

test:
	$(TASKS) test

lint:
	$(TASKS) lint

format:
	$(TASKS) format

typecheck:
	$(TASKS) typecheck

compile:
	$(TASKS) compile

smoke:
	$(TASKS) smoke

load:
	$(TASKS) load

check:
	$(TASKS) check

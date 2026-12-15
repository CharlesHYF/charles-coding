# 同步只更新具备归属记录的文件。
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
.PHONY: default sync uninstall preview build verify acceptance
default: sync

sync preview uninstall:
	@$(PYTHON) -B -m tools.sync $@

build:
	@$(PYTHON) -B -m tools.resources.build build

verify:
	@$(PYTHON) -I -B tools/verify.py

acceptance:
	@$(PYTHON) -B -m tools.acceptance

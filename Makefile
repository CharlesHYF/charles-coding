# M1.1 开放构建和独立校验，客户端同步留给 M1.3。
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
.PHONY: default sync uninstall preview build verify
default sync uninstall:
	@echo '客户端同步和卸载尚未启用。可用 make preview 查看资源计划。' >&2
	@exit 2

preview build:
	@$(PYTHON) -B -m tools.resources.build $@

verify:
	@$(PYTHON) -I -B tools/verify.py

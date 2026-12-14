# M1.1 仅开放工作区资源构建，客户端同步留给 M1.3。
PYTHON ?= python3
.PHONY: default sync uninstall preview build
default sync uninstall:
	@echo '客户端同步和卸载尚未启用。可用 make preview 查看资源计划。' >&2
	@exit 2

preview build:
	@$(PYTHON) -B -m tools.resources.build $@

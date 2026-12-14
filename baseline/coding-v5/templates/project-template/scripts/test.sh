#!/bin/bash
# 测试总入口
# 创建日期：2026-07-29
# 修改日期：2026-12-02
set -e

echo "运行测试..."

# 实际被执行的测试套件计数;全程为 0 视为"未真正跑测试",按交付红线判失败
RAN=0

# 目录下是否有 Python 测试文件(跳过依赖与虚拟环境目录)
has_python_tests() {
	local found
	found="$(find "$1" \( -name node_modules -o -name .venv -o -name venv -o -name .git \) -prune -o \( -name 'test_*.py' -o -name '*_test.py' \) -print -quit)"
	[ -n "${found}" ]
}

# 按构建文件识别应用目录的生态并执行对应测试,同一目录命中多种生态时逐个执行
run_app_tests() {
	local app_dir="$1"

	if [ -f "${app_dir}/pom.xml" ]; then
		echo "Java 测试(${app_dir})..."
		(cd "${app_dir}" && mvn test)
		RAN=$((RAN + 1))
	elif [ -f "${app_dir}/build.gradle" ] || [ -f "${app_dir}/build.gradle.kts" ]; then
		echo "Gradle 测试(${app_dir})..."

		if [ -x "${app_dir}/gradlew" ]; then
			(cd "${app_dir}" && ./gradlew test)
		else
			(cd "${app_dir}" && gradle test)
		fi

		RAN=$((RAN + 1))
	fi

	if [ -f "${app_dir}/go.mod" ]; then
		echo "Go 测试(${app_dir})..."
		(cd "${app_dir}" && go test ./... -cover)
		RAN=$((RAN + 1))
	fi

	# Rust:格式化与 clippy 也是交付闸门,先于测试执行
	if [ -f "${app_dir}/Cargo.toml" ]; then
		echo "Rust 格式化、静态检查与测试(${app_dir})..."
		(cd "${app_dir}" && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
		RAN=$((RAN + 1))
	fi

	if [ -f "${app_dir}/pyproject.toml" ]; then
		echo "Python 测试(${app_dir})..."
		(cd "${app_dir}" && uv run pytest --cov --cov-fail-under=80)
		RAN=$((RAN + 1))
	# 老项目常见的 requirements.txt / setup.py 布局:有测试文件才执行,存量代码不设覆盖率门槛;没装 pytest 时用标准库 unittest
	elif { [ -f "${app_dir}/requirements.txt" ] || [ -f "${app_dir}/setup.py" ]; } && has_python_tests "${app_dir}"; then
		echo "Python 测试(${app_dir})..."

		if python3 -c 'import pytest' 2> /dev/null; then
			(cd "${app_dir}" && python3 -m pytest)
		elif [ -d "${app_dir}/tests" ]; then
			(cd "${app_dir}" && python3 -m unittest discover -s tests)
		else
			(cd "${app_dir}" && python3 -m unittest discover -s . -p 'test_*.py')
		fi

		RAN=$((RAN + 1))
	fi

	if [ -f "${app_dir}/package.json" ]; then
		echo "Node 测试(${app_dir})..."
		(cd "${app_dir}" && npm test --if-present)
		RAN=$((RAN + 1))
	fi
}

# 单应用仓库:根目录即应用
run_app_tests "."

# 多应用仓库:apps/ 下每个应用、packages/ 下每个共享库按自己的构建文件再检测一遍
for app_dir in apps/*/ packages/*/; do

	if [ ! -d "${app_dir}" ]; then
		continue
	fi

	run_app_tests "${app_dir%/}"
done

# E2E(可选):仅作补充,不计入 RAN
echo "E2E 测试..."
if command -v playwright &> /dev/null; then
	npx playwright test
elif [ -f node_modules/.bin/cypress ]; then
	npx cypress run
else
	echo "[SKIP] 未找到 E2E 工具，跳过。"
fi

# 交付红线:至少跑过一种测试;确无测试的原型/脚本项目须显式 ALLOW_NO_TESTS=1
if [ "${RAN}" -eq 0 ]; then

	if [ "${ALLOW_NO_TESTS:-0}" = "1" ]; then
		echo "[WARN] 未执行任何测试,但 ALLOW_NO_TESTS=1 已显式放行。"
	else
		echo "[NG] 未执行任何测试(根目录、apps/*/ 与 packages/*/ 下均未找到 pom.xml/build.gradle(.kts)/go.mod/Cargo.toml/pyproject.toml/package.json,或 requirements.txt/setup.py 下没有测试文件)。原型或脚本项目请用 ALLOW_NO_TESTS=1 make check 显式放行。"
		exit 1
	fi
fi

echo "[OK] 测试执行完毕(实际执行 ${RAN} 类)。"

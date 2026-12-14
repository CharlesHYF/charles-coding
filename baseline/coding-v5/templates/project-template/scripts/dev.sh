#!/bin/bash
# 启动本地开发环境
# 创建日期：2026-07-29
# 修改日期：2026-12-01
set -e

echo "启动开发环境..."

# 确保 Docker 服务运行
docker-compose up -d

# 按构建文件在后台启动应用目录的开发服务,命令为示例,按项目实际调整
start_app_dev() {
	local app_dir="$1"

	# 示例: Spring Boot
	if [ -f "${app_dir}/pom.xml" ]; then
		echo "启动 Java 应用(${app_dir})..."
		(cd "${app_dir}" && mvn spring-boot:run) &
	elif [ -f "${app_dir}/build.gradle" ] || [ -f "${app_dir}/build.gradle.kts" ]; then
		echo "启动 Gradle 应用(${app_dir})..."
		(cd "${app_dir}" && ./gradlew bootRun) &
	fi

	# 示例: FastAPI,把 app 换成 src/ 下的实际包名
	if [ -f "${app_dir}/pyproject.toml" ]; then
		echo "启动 Python 应用(${app_dir})..."
		(cd "${app_dir}" && uv run uvicorn app.main:app --reload --app-dir src) &
	fi

	# 示例: Go,启动 cmd/ 下第一个程序
	if [ -f "${app_dir}/go.mod" ]; then
		local cmd_dirs=("${app_dir}"/cmd/*/)

		if [ -d "${cmd_dirs[0]}" ]; then
			echo "启动 Go 应用(${app_dir})..."
			(cd "${app_dir}" && go run "./cmd/$(basename "${cmd_dirs[0]}")") &
		fi
	fi

	# 示例: Rust
	if [ -f "${app_dir}/Cargo.toml" ]; then
		echo "启动 Rust 应用(${app_dir})..."
		(cd "${app_dir}" && cargo run) &
	fi

	# 示例: Vite / Next.js 前端或 Node 服务
	if [ -f "${app_dir}/package.json" ]; then
		echo "启动 Node 应用(${app_dir})..."
		(cd "${app_dir}" && npm run dev) &
	fi
}

# 单应用仓库:根目录即应用
start_app_dev "."

# 多应用仓库:apps/ 下每个应用按自己的构建文件再检测一遍
for app_dir in apps/*/; do

	if [ ! -d "${app_dir}" ]; then
		continue
	fi

	start_app_dev "${app_dir%/}"
done

# 等待所有后台进程
wait

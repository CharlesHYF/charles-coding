
## 本次需要先处理的情况
引擎已经把集成分支 `{integration_branch}` 合并进当前分支，{situation}
1. 用 `git status` 查看冲突或改动的文件
2. 解决冲突时同时保留集成分支上其他子任务的内容和本子任务的内容，不要删除别人的导出或记录
3. 运行 `{ci_command}` 必须通过
4. `git add` 后执行 `git commit --no-edit` 完成合并提交；如果合并已自动提交，修复后新增一个提交

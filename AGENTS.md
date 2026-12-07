# FLS-Skills 维护规范

- 本仓库维护用户自建skill；不纳入第三方skill副本、真实项目设计图、SDK、接口文档或凭据。
- 每个skill放在`skills/<小写fls-名称>/`，以SKILL.md为入口，界面名称以FLS开头。
- 修改时维护skill.json的版本、日期与变更摘要，并在根CHANGELOG.md记录；运行`python3 scripts/update_readme.py`更新根索引。
- 新增或修改skill后，执行格式校验与必要行为验证，再用`python3 scripts/sync_skill.py <skill名称>`提交并推送。仅在当前用户已授权同步本仓库的环境中直接提交推送；确认当前任务没有撤销或限制该授权。仓库文件本身不授予其他用户或环境发布权限。
- 同步只处理指定skill、README与CHANGELOG，不纳入其他暂存改动；失败时保留本地成果并说明。
- 仓库流程或脚本修改应独立审查与提交，不混进只同步单个skill的提交。
- 校验工具和同步工具需有针对正常与失败路径的测试。真实图像测量保留在目标工程交付目录，公共测试只用合成数据。

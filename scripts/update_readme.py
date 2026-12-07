#!/usr/bin/env python3
"""Generate the repository README from local skill metadata (stdlib only)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def render(root=ROOT):
    entries = []
    for p in sorted((root / "skills").glob("*/skill.json")):
        item = json.loads(p.read_text())
        if item["name"] != p.parent.name or not re.fullmatch(r"fls-[a-z0-9-]+", item["name"]):
            raise ValueError(f"Invalid skill identity: {p}")
        if not (p.parent / "SKILL.md").is_file():
            raise ValueError(f"Missing SKILL.md: {p.parent}")
        entries.append(item)
    lines = ["# FLS Skills", "", "个人自建 Skill 仓库，维护可复用的开发与设计协作流程。文档以中文为主，skill 标识使用小写 `fls-` 前缀，显示名称使用 `FLS` 前缀。", "", "## Skill 索引", "", "| Skill | 用途 | 版本 | 更新日期 | 最近变更 |", "| --- | --- | --- | --- | --- |"]
    def cell(s):
        return str(s).replace("|", "&#124;").replace("\n", " ")
    for i in entries:
        lines.append(f"| [{cell(i['display_name'])}](skills/{i['name']}/SKILL.md) · `{i['name']}` | {cell(i['description'])} | {cell(i['version'])} | {cell(i['updated'])} | {cell(i['changes'])} |")
    lines += ["", "## 安装与使用", "", "克隆到自己的开源项目目录后，在仓库根目录执行（目标已存在时先核对，不覆盖）：", "", "```sh", "mkdir -p ~/.codex/skills", 'ln -s "$PWD/skills/fls-ios-ui-spec" ~/.codex/skills/fls-ios-ui-spec', "```", "", "默认安装目录为 `~/.codex/skills`；使用自定义 CODEX_HOME 时改为对应目录。skill 列表可能需要新建会话或重新加载后出现。其他支持 SKILL.md 的工具可按其安装方式使用 skill 目录。", "", "调用示例：", "", "```text", "请使用 $fls-ios-ui-spec，只测量这张设计图的导航栏，", "输出原图约束标注、字体颜色参数和 SwiftUI 开发提示词。", "```", "", "## 新增、修改与同步", "", "1. 将自建 skill 放入 `skills/<fls-名称>/`，维护 `SKILL.md` 和 `skill.json`，必要时增加 references、assets、scripts。", "2. 更新版本、日期、变更摘要，并在 [CHANGELOG.md](CHANGELOG.md) 记录变化。", "3. 运行 skill 格式校验、相关测试与 `python3 scripts/update_readme.py`。", "4. 检查公开内容后执行 `python3 scripts/sync_skill.py <skill名称>`；先用 `--dry-run` 查看同步范围。", "", "同步工具只提交指定 skill、README 与 CHANGELOG，要求暂存区为空；遇到冲突、不安全文件或推送失败立即停止。它不会自动扫描或上传其他目录，也不会后台运行。自动归档依赖执行任务的 Codex 加载本机协作规则并调用该流程；本仓库本身不构成跨设备自动化。", "", "`skill.json` 字段：name、display_name、description、version、updated、changes。README 索引由这些元数据生成，禁止单独手改索引。", "", "## 验证与公开边界", "", "```sh", "python3 -m unittest discover -s tests -v", "python3 scripts/update_readme.py --check", "```", "", "格式检查遵循 Codex skill-creator 提供的 quick_validate.py（按本机安装位置调用）。交付检查工具仅验证结构与文件一致性，不能证明视觉还原正确；真实设计需另外查看标注图并按需运行原生验证。", "", "本仓库只放自建通用规范、模板与合成测试，不上传项目设计图、商业资源包、SDK、接口配置或凭据。不批量搬运已有第三方 skill。公开使用请自行确认目标项目资源的分发权限。", "", "[变更记录](CHANGELOG.md) · [仓库维护规则](AGENTS.md)", ""]
    return "\n".join(lines)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    path = ROOT / "README.md"
    if args.check:
        if not path.exists() or path.read_text() != expected:
            raise SystemExit("README index is stale; run scripts/update_readme.py")
        print("README index is current")
    else:
        path.write_text(expected)
        print("README updated")

# 验证记录

日期：2026-12-07

- `python3 -m unittest discover -s tests -v`：17 项通过。
- `python3 scripts/update_readme.py --check`：索引与元数据一致。
- Codex skill-creator 的 `quick_validate.py skills/fls-ios-ui-spec`：通过。
- 测试使用合成 SVG 和临时目录，覆盖导航栏、固定宽度且内容高度受限的弹窗交付结构，CSV/JSON 一致性、未知值、单位、资源哈希、离线依赖、ZIP 内容与路径校验。
- 同步流程测试覆盖指定目录范围、只读预检、暂存区保护、远端地址、凭据与私有二进制拦截、符号链接和不完整 frontmatter。

这些测试验证工具的行为与交付结构，不代表已完成真实设计图测量、图像解码、视觉比对、SwiftUI 编译或设备运行。后续使用 skill 生成实际设计交付时，仍需单独记录相应验证结果。

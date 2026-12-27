# ClaimCraft · 中文专利权利要求形式检查

提交专利申请前，权利要求书里最容易出的形式错误：编号跳号、从属权利要求引用了后面的权利要求、多项从属权利要求又引用了另一个多项从属权利要求、`所述` 术语找不到引用基础、出现“大约/优选”等模糊词。

ClaimCraft 是一个智能体 Skill 加离线 Python 检查器，用来自动检查中文专利权利要求书。它解析权利要求、构建引用关系树，并报告形式缺陷，生成可交互的 HTML/JSON 报告。

> **仅作形式检查，不构成法律意见。** 最终权利要求应由专利代理师或律师审核；规则为启发式检查，请以现行《专利审查指南》为准。

## 一分钟体验

在项目根目录用 Python 3.9 或更高版本执行，无需第三方依赖。

```sh
python skills/claim-craft/scripts/claim_craft.py scan demo/patent.md
python skills/claim-craft/scripts/claim_craft.py audit demo/patent.md --out demo/preview
```

打开 `demo/preview/report.html`。合成示例故意包含：引用后面的权利要求、多项从属引用多项从属、`所述存储器` 缺少引用基础、模糊词、独立权利要求缺少“其特征在于”、以及说明书里不存在的附图标记。检查结果为 **2 个 ERROR、5 个 WARN、0 个 INFO**，退出码为 2。

## 检查内容

| 级别 | 检查 |
|---|---|
| ERROR | 编号重复/跳号、权利要求1从属、自引用/前向引用/未知引用、多项从属引用多项从属、缺少独立权利要求、孤立从属 |
| WARN | `所述/上述` 可能的引用基础缺失、模糊/禁用词（大约、优选、例如、等等、必要时等）、独立权利要求缺少“其特征在于”、附图标记未在说明书出现 |
| INFO | 从属权利要求缺少“其特征在于”、权利要求超过10项、未提供说明书 |

完整规则代码与限制见 [规则说明](skills/claim-craft/references/rules.md)。

## 让智能体使用

把整个 `skills/claim-craft` 文件夹复制到智能体的 skill 目录，例如 Codex 的 `$CODEX_HOME/skills` 或 `~/.codex/skills`，也可以放到 Claude Code 项目的 `.claude/skills` 下。新开会话后试试：

> 用 $claim-craft 检查这份中文专利权利要求书，列出编号、引用关系、引用基础和模糊词问题，画出引用树，并给出最小的形式修改建议。不要未经确认改写技术方案。

## 命令与退出码

```sh
python skills/claim-craft/scripts/claim_craft.py scan <权利要求文件>
python skills/claim-craft/scripts/claim_craft.py audit <权利要求文件> [--description <说明书文件>] --out <报告目录>
```

| 退出码 | 含义 |
|---:|---|
| 0 | 没有 ERROR 和 WARN（允许 INFO） |
| 1 | 至少一个 WARN，没有 ERROR |
| 2 | 至少一个 ERROR，或输入/参数无效 |

## 范围与限制

- 离线、只用 Python 标准库、不联网。
- 仅做形式启发式检查，不构成法律意见，不评价新颖性、创造性或侵权。
- 引用基础和模糊词检查可能存在误报/漏报，请人工复核。
- 报告包含权利要求文本，私有专利草稿请把报告留在本地。

## 许可证

MIT。示例数据全部为合成数据，不包含任何私有信息。

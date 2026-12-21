# 贡献指南

感谢你对 files-updown 的关注！本文档描述了参与本项目的流程和约定。

## 如何贡献

### 报告问题

提交 Issue 前请先：

1. 检查 [Issue 列表](../../issues) 中是否已有相同问题
2. 确认问题可复现（提供最小复现步骤）
3. 描述你期望的行为和实际发生的行为

提交 Issue 时，请提供：

- 使用的版本号
- 复现步骤
- 相关日志或错误信息
- 操作系统与 Python 版本

### 提交代码

1. **Fork 本仓库**，并 clone 到本地

   ```bash
   git clone https://github.com/<your-username>/files-updown.git
   cd files-updown
   ```

2. **创建特性分支**（从 `main` 分支切出）

   ```bash
   git checkout -b feat/your-feature
   # 或
   git checkout -b fix/your-bugfix
   ```

3. **安装开发依赖**

   ```bash
   pip install -r requirements.txt
   pip install pytest pytest-asyncio httpx ruff
   ```

4. **进行修改**，确保遵循下方代码风格

5. **运行测试**，确保所有测试通过

   ```bash
   pytest tests/ -v
   ```

6. **提交代码**，遵循下方的 commit message 规范

7. **推送到 Fork**，并向主仓库提交 Pull Request

## 代码风格

- 使用 [ruff](https://docs.astral.sh/ruff/) 进行代码格式化与检查
- 遵循 PEP 8 约定
- 行宽不超过 100 字符
- 函数 / 类 / 模块需有 docstring（中文或英文均可，保持一致）

提交前可手动运行：

```bash
ruff check .
ruff format .
```

## Commit Message 规范

项目遵循 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/) 规范：

```
<type>(<scope>): <subject>

<body>

<footer>
```

### type 类型

| 类型 | 说明 |
|------|------|
| `feat` | 新增功能 |
| `fix` | 修复缺陷 |
| `docs` | 仅修改文档 |
| `style` | 代码格式调整（不影响逻辑） |
| `refactor` | 重构（既不新增功能也不修复缺陷） |
| `perf` | 性能优化 |
| `test` | 增加测试 |
| `chore` | 构建过程或辅助工具的变动 |

### 示例

```
feat(upload): 支持分块上传大文件

- 新增分块上传接口
- 支持断点续传
```

## Pull Request 规范

- PR 标题清晰描述变更内容
- PR 描述中说明变更的动机与影响
- 关联相关 Issue（如 `Closes #123`）
- 包含充分的测试用例

## 测试要求

- 新增功能需包含测试用例
- 修复缺陷需补充回归测试
- 保持所有测试通过（`pytest tests/ -v`）

## 行为约定

- 保持建设性的沟通
- 尊重不同的观点与决策
- 拒绝任何形式的骚扰或攻击性言论

## 许可证

提交贡献即表示你同意变更将基于项目的 Apache License 2.0 许可证。
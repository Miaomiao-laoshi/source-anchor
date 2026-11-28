<p align="center">
  <img src="assets/logo.svg" width="88" alt="Source Anchor logo" />
</p>

# Source Anchor（核心锚点与防幻觉隔离）

[English](README.md) | 简体中文

**把用户提交的内容锁定为不可篡改的核心基准（`USER-ANCHOR`），严格隔离 AI 推测与疑似 AI 污染的网络信息，防止长对话遗忘、跑偏与误差累积。**

原生兼容 **DeepSeek Harness (`dsh`)**、**Google Antigravity**、**Claude Code**、**Codex** 与 **Cursor**。

---

## 为什么做这个项目？

很多现有的防幻觉 Skill 只关心“写代码时有没有瞎编 API 或假装跑通测试”，但在日常使用和长对话里，真正让人头疼的往往是另外三类问题：

1. **长对话失忆与跑偏**：对话轮次一长或触发上下文压缩后，AI 逐渐遗忘或悄悄篡改你最开始定下的核心主题与限制条件。
2. **“你画我猜”式误差累积**：第 1 轮 AI 自己做了个未经证实的推测；第 3 轮 AI 把自己上一轮的推测当成“既定事实”继续推演，越编越离谱。
3. **来源混杂与网络 AI 二次污染**：评论区未经核实的说法、网上大量流通的 AI 生成错误图片/洗稿文章，被直接揉进回答或生图提示词中，污染了你原本提交的真实素材。

`Source Anchor` 通过 **“常驻行为约束（`AGENTS.md`） + 按需工作流（`SKILL.md`） + 外部不可变账本（`anchor_ledger.py`）”** 在使用层解决上述问题。

> 说明：Skill 运行在**推理与对话层**，无法改变上游开源/闭源大模型预训练权重里的训练数据污染；它的核心作用是管住当前会话里的**信息来源边界、记忆锚点与推理回灌**。

---

## 四级来源隔离模型

| 层级 | 标签 | 可变性 | 含义与约束 |
| :--- | :--- | :--- | :--- |
| 1 | `[USER-ANCHOR]` | **不可篡改**（仅用户本人确认可改） | 用户提交的核心主题、原话约束、上传文件/图片、明确更正 |
| 2 | `[VERIFIED-TOOL]` | 凭一手证据升级 | 本轮通过读取本地文件、执行命令或核查一手官方资料直接实测得到的事实 |
| 3 | `[WEB-UNVERIFIED]` | 隔离区，不得单独当事实 | 网络搜索摘要、评论区说法、二手转载、来路不明或疑似 AI 生成的网图 |
| 4 | `[AI-HYPOTHESIS]` | 临时态，严禁自我回灌 | AI 自己的推测、草稿、补充设想或未经重新核实的记忆 |

**核心铁律：**
- 任何外部检索内容或 AI 推测，都**不得静默修改或稀释** `[USER-ANCHOR]`。
- 上一轮未核实的 `[AI-HYPOTHESIS]` **绝不作为下一轮的既定前提**继续叠加推演。
- 生图提示词与资料研判时，必须显式隔离**用户原图/原话要求**与**外部未核实网图/模型脑补细节**。

---

## 安装与接入

### 1. DeepSeek Harness (`dsh`)

**方式一：原生 DSH Skill + 全局 `AGENTS.md`（推荐，零依赖、支持热加载）**

Windows（PowerShell）：
```powershell
.\scripts\install.ps1 -Target dsh
```

macOS / Linux：
```sh
sh ./scripts/install.sh --target dsh
```

安装脚本会自动完成两件事（并支持安全卸载）：
- 将技能安装到 `~/.dsh/skills/source-anchor/`（由 `@deepseek-ai/dsh-skill-filesystem` 自动发现并监听）
- 将常驻规则以 `<!-- source-anchor:start --> ... <!-- source-anchor:end -->` 标记块写入 `~/.dsh/AGENTS.md`（由 `@deepseek-ai/dsh-agent-instructions` 自动加载，**不会覆盖你原本的自定义规则**）

**方式二：项目级接入**
将 `skills/source-anchor/` 复制到项目目录 `.dsh/skills/source-anchor/`（或 `.agents/skills/source-anchor/`），将 `rules/AGENTS.md` 合并到项目根目录 `AGENTS.md`。

**方式三：DSH Cordis 插件入口（`dsh-source-anchor`）**
仓库根目录同时提供 `package.json` 与 `lib/index.js`（实现 `ctx.skills.registerProvider(...)`，零第三方运行时依赖），兼容 Cordis 插件化分发场景。

---

### 2. Google Antigravity

Windows（PowerShell）：
```powershell
.\scripts\install.ps1 -Target antigravity
```

macOS / Linux：
```sh
sh ./scripts/install.sh --target antigravity
```

将插件包（`plugin.json`、`rules/AGENTS.md`、`skills/source-anchor/`、`assets/logo.svg`）安装到 `~/.gemini/config/plugins/source-anchor/`。

---

### 3. 一键全平台安装与卸载

```powershell
# 同时安装到 dsh、antigravity、claude、~/.agents
.\scripts\install.ps1 -Target all

# 干净卸载（仅移除 source-anchor 技能目录与标记区块，保留你原有的其他规则）
.\scripts\install.ps1 -Target all -Uninstall
```

---

## 外部不可变锚点账本（`anchor_ledger.py`）

针对长对话，`skills/source-anchor/scripts/anchor_ledger.py` 提供零第三方依赖的持久化账本（同时生成 JSON 与可读 Markdown 视图），并在代码层加了防误改校验：

```bash
# 1. 初始化并锁定用户的核心主题
python skills/source-anchor/scripts/anchor_ledger.py init \
  --topic "严格基于我上传的图纸与原话编写说明，拒绝采信未核实的论坛评论" \
  --ledger .dsh/anchor_ledger.json

# 2. 写入不可篡改的用户基准
python skills/source-anchor/scripts/anchor_ledger.py add \
  --ledger .dsh/anchor_ledger.json \
  --tier USER-ANCHOR \
  --content "必须保留原图尺寸与结构约束"

# 3. 隔离评论区/网络未实证信息（标明潜在污染风险）
python skills/source-anchor/scripts/anchor_ledger.py add \
  --ledger .dsh/anchor_ledger.json \
  --tier WEB-UNVERIFIED \
  --source "bilibili-comment" \
  --synthetic-risk "unverified-hearsay" \
  --content "某评论声称网传新版参数已改动"

# 4. 长对话随时执行漂移审计
python skills/source-anchor/scripts/anchor_ledger.py audit \
  --ledger .dsh/anchor_ledger.json
```

脚本内置硬性守卫：
- 尝试修改 `USER-ANCHOR` 时若未显式传入 `--user-confirmed-revision`，直接返回退出码 `2` 并拦截。
- 尝试把任何条目升级为 `VERIFIED-TOOL` 时若未提供 `--evidence`，直接返回退出码 `2` 并拦截。

---

## 运行测试

```bash
python -m unittest discover -s tests -v
```

## 开源协议

[MIT](LICENSE)

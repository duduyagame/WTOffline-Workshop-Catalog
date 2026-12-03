# WTOffline Workshop Catalog · WTOffline 创意工坊目录

[Public index / 公开索引](catalog.json) · [Submit a MOD / 投稿](https://github.com/duduyagame/WTOffline-Workshop-Catalog/issues/new?template=share.md) · [Windows tool / Windows 工具](https://github.com/duduyagame/WTOffline-MOD-Workshop/releases/latest) · [MOD docs / 开发手册](https://wto-project.net/mod-docs)

**中文**　这是 WTOffline MOD 管理工具的独立公开目录，不存放玩家程序、作者 MOD 安装包或工具源码。无需给玩家分发账号令牌，也不用自建服务器。空目录表示还没有审核通过的投稿，不会用演示卡片假装已有作品。

1. **发布**：在你自己的公开 GitHub 仓库发布稳定版 Release（例如 `v1.2.3`），上传真正可安装的 ZIP；不要用 GitHub 自动生成的 Source code。压缩包根目录或唯一一层包装目录内必须有 `mod.jsonc`，清单 ID 固定，版本与 Release 一致。
2. **投稿**：管理工具 → 创意工坊 → 分享 MOD。填写名称、介绍、使用方法、仓库、标签，可附最多三张有权发布的截图。在 GitHub 登录并提交 Issue。无照片不影响投稿，客户端从 50 张备用海报中选图。
3. **上架**：维护者审核后，把元数据快照合入 `approved/`。自动任务检查最新稳定版的确切 ZIP、清单 ID / 版本、包大小及 SHA-256，通过才发布。修改原 Issue 不会自动改变上架内容。请勿在帖子或 ZIP 内上传个人信息或密钥。
4. **更新**：批准后和约每 30 分钟复查一次，可手动运行 Actions。客户端轮询这个索引，**不是实时推送**；GitHub 调度、缓存和网络会带来延迟。更新需用户选择；在游戏内载入脚本前请先信任作者。作者更换仓库、包名规则或同版本替换 ZIP，需要维护者介入。

**English**　This independent public registry powers the WTOffline desktop Workshop. It contains catalog metadata and its indexer, **not** the desktop application's source, installers, or hosted MOD packages. An empty index means no submissions have been approved.

1. Publish a stable GitHub Release in your public repository and attach the installable ZIP (not GitHub's generated source archive). Its single `mod.jsonc` must be at the root or one folder below, with the registered MOD ID and the same version as the release.
2. Open **Workshop → Share MOD** in the desktop app. Enter the name, description, usage, repository and tags. Optionally attach up to three screenshots you have permission to publish, then submit the GitHub Issue. Without images, the client chooses from 50 fallback covers.
3. A maintainer checks authorship, content and metadata, then commits the approved snapshot. Editing an Issue never edits a listing. Assets are compared against their digest and inspected without executing scripts.
4. The index refreshes after approvals and normally twice an hour. Clients poll it without a token; updates are **eventually consistent**, not push notifications. Only install MODs from authors you trust.

**Maintainers / 维护者** → [Review procedure and schema / 审核与格式](approved/README.md). Workflows only run trusted default-branch code. API references: [latest release](https://docs.github.com/en/rest/releases/releases#get-the-latest-release), [asset digest](https://docs.github.com/en/rest/releases/assets#get-a-release-asset), [GitHub schedule limits](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

War Thunder artwork and submitted images remain the property of their respective rights holders. This is a community project, not an official Gaijin product. The desktop tool and WTOffline project are free; do not pay a reseller.
海报及作者截图的权利属于各自权利人；本社区项目不代表 Gaijin。工具和 WTOffline 项目免费，请勿向卖家付款。

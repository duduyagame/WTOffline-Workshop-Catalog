# Reviewed snapshots / 已审核快照

This directory contains metadata only. Empty is a valid catalog. A GitHub Issue, label, reaction, or edit is **not** approval.
此目录只放元数据，尚无条目时为空是正常状态。Issue、标签、表情或编辑都**不等于批准**。

Maintainers: confirm the submitter owns or is authorized to publish the author's MOD. Read the actual manifest and review the MOD (server scripts can execute code **in the game**). Review image permissions and any URLs in the instructions. Look up the numeric repository ID using the public `https://api.github.com/repos/OWNER/REPOSITORY` endpoint. Review the asset naming rule; do not approve a repository-wide wildcard. Manually copy only approved fields into `approved/<id>.json` on main via a reviewed commit/PR. The first release is inspected by the catalog builder, as are new stable versions. New upstream code is **not human-reviewed by this automatic check**; only admit publishers you trust.
维护者：核实投稿者与作者的关系、截图权利、用法链接、脚本行为，阅读实际 MOD 清单，确认 ZIP 名和 GitHub 仓库数字 ID。只复制以下已核对字段，以审核提交/PR 合入 main。自动检查不代表人工审查了作者未来发表的每个版本，谨慎接纳作者。Issue 后续编辑不会同步到已批准的快照。

Example shape only (do not add this example as a real item):
仅作语法示意（不要作为真实条目加入）：

```json
{
  "id": "maker.mod",
  "name": "MOD name",
  "description": "What this MOD changes",
  "usage": "How to use it",
  "repo": "https://github.com/OWNER/REPOSITORY",
  "repositoryId": 123456,
  "assetPattern": "Maker-Mod-{version}.zip",
  "tags": ["missions"],
  "photos": [],
  "posterId": "",
  "issue": 123
}
```

- `id`: must exactly match `mod.jsonc`; 1–64 lowercase letters, digits, dot, underscore or hyphen, starting with a letter/digit. Must be unique.
- `assetPattern`: one literal ASCII ZIP filename, optionally with one `{version}` marker; no wildcards or source-code ZIPs.
- `tags`: 1–30 known client tag slugs. `photos`: up to 3 reviewed `https://github.com/user-attachments/assets/<UUID>` URLs. `posterId`: empty (client's deterministic fallback) or one of the 50 values in `poster-ids.json`.
- `issue`: positive issue number for provenance, never fetched by the publisher. `repositoryId` guards against repository reuse/recreation.
- Keys and types are checked strictly. Name ≤100 characters; description and usage ≤3,000 each. All entries use UTF-8.
- Catalog packages may be at most 128 MiB compressed / 512 MiB expanded. Windows executables, DLLs, shell launchers and OS scripts are not accepted; WTOffline server TypeScript is allowed but never executed by the indexer. A new release must get a new version/tag. If an upstream check fails, the last approved digest remains pinned instead of publishing unvalidated bytes.
- [GitHub schedule limits](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule): after 60 days of inactivity in a public repo GitHub disables scheduled workflows. Re-enable this workflow in Actions before expecting new updates. 审核后如长期无活动，确认 Actions 定时任务仍开启；维护者可手动触发。
- To delist, remove the approved JSON on main; the next successful build removes the item from the public index. To update a description/owner, review and commit a new snapshot. Unlisting is not remote uninstallation.
- 本地以 `python -B tools/build_catalog.py --check` 检查字段；`python -B -m unittest discover -s tools -p "test_*.py"` 执行测试。目录维护无需玩家令牌，也不要向作者索取令牌。

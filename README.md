# AUTO-MAS M9A Plugins

AUTO-MAS 的 M9A 专属 MaaFW project pack 与一键安装聚合包。

## Packages

- `automas-script-maafw-pack-m9a`：注册 M9A project pack，并声明与多 ABI
  MaaFW 运行路由兼容的最低脚本版本。
- `automas-m9a`：一键安装 M9A 所需的普通 MaaFW 插件栈，包括 Runtime Pool
  与 Runner；需要托管资源管理时可选安装 `managed` extra。

通用 MaaFW 运行栈由独立的 `automas-maafw` 仓库维护和发布。

## Release

先等待 MaaFW 仓的 Project Update 0.2.2、Runtime Pool 0.2.0、Runner 0.4.0、
Script 0.1.11 与 Pack 0.1.6 均可从 PyPI 安装，再发布
`automas-script-maafw-pack-m9a` 0.1.6，最后发布聚合包 `automas-m9a` 0.1.6。

`automas-m9a` 的普通安装保留完整的 MaaFW 运行能力；Project Store 与 Managed
资源路由位于显式的 `managed` optional extra：

```powershell
pip install automas-m9a
pip install "automas-m9a[managed]"
```

## Development

```powershell
uv sync --all-packages --group dev
```


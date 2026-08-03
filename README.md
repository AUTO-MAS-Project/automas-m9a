# AUTO-MAS M9A Plugins

AUTO-MAS 的 M9A 专属 MaaFW project pack 与一键安装聚合包。

## Packages

- `automas-script-maafw-pack-m9a`：注册 M9A project pack，并声明与多 ABI
  MaaFW 运行路由兼容的最低脚本版本。
- `automas-m9a`：一键安装 M9A 所需的完整 MaaFW/Managed 插件栈，包括
  Project Store、Runtime Pool 与 Managed 资源管理。

通用 MaaFW 运行栈由独立的 `automas-maafw` 仓库维护和发布。

## Release

先等待 MaaFW 仓的 Project Store 0.2.2、Runtime Pool 0.2.0、Runner 0.4.0、
Script 0.1.11 与 Managed 0.3.0 均可从 PyPI 安装，再发布
`automas-script-maafw-pack-m9a` 0.1.5，最后发布聚合包 `automas-m9a` 0.1.5。

## Development

```powershell
uv sync --all-packages --group dev
```


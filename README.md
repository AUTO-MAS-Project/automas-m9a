# AUTO-MAS M9A Plugins

AUTO-MAS 的 M9A 专属 MaaFW project pack 与一键安装聚合包。

## Packages

- `automas-script-maafw-pack-m9a`：注册 M9A project pack，并声明与多 ABI
  MaaFW 运行路由兼容的最低脚本版本。
- `automas-m9a`：一键安装 M9A 所需的普通 MaaFW 插件栈，包括 Runtime Pool
  与 Runner。Managed 与 Project Store 路由暂不随 0.1.6 聚合包发布，待宿主契约
  完成后再单独加入。

通用 MaaFW 运行栈由独立的 `automas-maafw` 仓库维护和发布。

## Release

先确认 MaaFW 仓的 Interface 0.2.0、Project Update 0.2.3、Agent Env 0.1.4、
Runner 0.4.0、Runtime Pool 0.2.0、ADB Controller 0.1.1、Win32 Controller 0.1.2
与 Script 0.1.13 均可从 PyPI 安装。发布时必须先发布并确认
`automas-script-maafw-pack-m9a` 0.1.6，再发布依赖它的聚合包
`automas-m9a` 0.1.6；不要在 pack 可安装前发布 meta-package。

`automas-m9a` 的普通安装保留完整的 MaaFW 运行能力：

```powershell
pip install automas-m9a
```

Managed 与 Project Store 支持会在宿主生命周期和 ABI 路由契约完成后延期发布，
当前版本不会声明或提供 `managed` extra。

## Development

```powershell
uv sync --all-packages --group dev
```


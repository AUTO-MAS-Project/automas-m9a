# automas-m9a

M9A 专项插件组合包（meta-package）。普通安装会自动拉入 M9A 所需的 MaaFW
运行插件。Managed 与 Project Store 资源路由尚未纳入当前宿主支持范围，延期到
后续版本，不会由 0.1.6 暴露安装入口。

## 安装

```powershell
pip install automas-m9a
```

## 包含的插件包

| 包名 | 职责 |
| --- | --- |
| automas-maafw-interface | MaaFW ProjectInterface 解析 |
| automas-maafw-project-update | MaaFW 项目资源升级 |
| automas-maafw-agent-env | MaaFW agent 命令计划与环境准备 |
| automas-maafw-runner | MaaFW 隔离运行服务（含 maafw 运行依赖） |
| automas-maafw-runtime-pool | 共享 MaaFW Runtime Pool 与便携 Python 的 `uv venv` 兜底 |
| automas-maafw-controller-adb | ADB controller |
| automas-maafw-controller-win32 | Win32 controller |
| automas-script-maafw | MaaFW 脚本适配插件 |
| automas-script-maafw-pack-m9a | M9A project pack 声明 |

## 说明

此包是纯依赖聚合包，不包含任何 Python 代码或插件入口点。普通安装会将 MaaFW
运行包安装到 `plugins/pypi/site-packages`，插件加载器会自动发现并注册它们。

0.1.6 将 M9A 注册为可独立创建的专项脚本类型，沿用 MaaFW 共用编辑器并提供
独立创建卡文案、搜索词和图标。普通运行栈要求 Script MaaFW 0.1.13，
下限继续对齐多 ABI Runtime Pool。Project Store 与 Managed 脚本包需要宿主提供
额外的托管生命周期与 ABI 路由能力，待该宿主契约完成后再单独发布；请勿将它们
作为 0.1.6 的安装依赖。

M9A 资源导入与资源版本升级兼容由
`automas-script-maafw-pack-m9a` 的 JSON resource profile/upgrade plan
契约提供；聚合包本身仍不保存资源或运行时代码。

# Changelog

## Unreleased

## 0.1.6

- M9A pack 显式注册为可独立创建的 `M9A` 专项类型，加入创建分组、创建卡
  文案/搜索词、MaaFW 共用编辑器和插件图标资源声明。
- 聚合包仅保留当前宿主支持的普通 MaaFW 运行能力；Project Store 与 Managed
  脚本包延期到宿主托管生命周期和 ABI 路由契约完成后，不在 0.1.6 暴露 extra。
- 发布顺序固定为先发布并确认 `automas-script-maafw-pack-m9a` 0.1.6，随后发布
  依赖它的 `automas-m9a` 0.1.6。

## 0.1.5

- M9A pack 提升到 0.1.5，并要求 `automas-script-maafw>=0.1.11`，对齐
  MaaFW 多 ABI Runtime Pool 的项目运行路由。
- 聚合包提升到 0.1.5，更新 Agent Env、Project Update、Runtime Pool、Runner
  与 Script 的最低版本，并显式加入 Project Store 和 Managed 脚本包；安装
  `automas-m9a` 即可获得完整的普通/托管 M9A 资源管理与运行依赖。

## 0.1.4

- 新增稳定、仅含 JSON 值的 M9A resource profile 与 resource upgrade plan
  契约。资源版本只读取合并后的 ProjectInterface `version`，不再信任可能
  已经过时的目录名。
- 资源升级按 task name 与稳定 entry 映射任务；新 interface 无法表示的
  任务、选项、case、preset 和 resource 原值会无损保存在 `orphans`，
  由资源管理器持久化计划后再决定是否应用。
- project pack 不再声明真实 M9A interface 中不存在的默认 resource
  `"resource"`；resource 选择始终来自导入后的实时 ProjectInterface。
- pack 显式依赖 `automas-maafw-interface>=0.2.0`，确保独立安装后也能解析、
  校验并规划实际 ProjectInterface，而不是依赖聚合包的传递安装顺序。
- 资源版本升级兼容是插件内契约；非插件版配置到插件版配置的转换仍由
  外置迁移工具负责，现有 `migration.py` 不接入插件启动或注册链。

## 0.1.3

- M9A schema 保留 `Notify.CustomWebhooks` 对象 JSON 字段；正式 dev_v2
  会生成插件自有的 `M9APluginUserConfig`，并通过
  `PluginScriptConfig.PluginData.Config` codec 往返保存该字段。
- 新 M9A 记录继承共享 MaaFW 脚本默认值，pack 仅专门化项目路径文案。
- 插件不再注册旧宿主配置类别名或进程内迁移器；非插件版到插件版的
  转换留给独立外置工具。
- project pack 的周期任务元数据改用当前 M9A entry：
  `Psychube`、`Limbo`、`Lucidscape`。
- 聚合包更新到 dev_v2 MaaFW 插件下限，并显式锁定包含 `uv venv`
  兜底的 Runtime Pool 0.1.1；同时要求 agent-env 0.1.2、project-update
  0.1.2、runner 0.3.2 与 script 0.1.8，避免解析到仅修复部分路径的旧组合。
- 增加声明唯一性、JSON 默认值、正式宿主生成模型/codec 与发布元数据
  回归测试。

## 0.1.2

- 预留的旧配置转换 helper 不再写入脚本专属的 controller 和 resource
  覆盖项；该 helper 不接入插件注册或启动链。
- 将 M9A pack 与聚合安装包的最低 MaaFW 依赖更新到 0.1.4。

## 0.1.1

- 将 M9A project pack 与聚合安装包从 AUTO-MAS 主仓迁移到独立仓库。
- 将最低 MaaFW 依赖更新到跨插件 controller 模型兼容版本。

## Current package versions

- `automas-script-maafw-pack-m9a`: 0.1.6
- `automas-m9a`: 0.1.6

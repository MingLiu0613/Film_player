# 开发验证经验

## LESSON-20261112-local-fixtures：受限 Windows 会话的测试临时目录

- Date: 2026-11-12
- Tags: windows, sandbox, validation
- Applicable scenarios: 本地 Qt 集成验证、测试生成文件。
- Severity: low
- Source: P0.1 验证首次失败。
- Problem: 标准临时目录创建后，沙箱无法在其中写入测试文件或清理目录。
- Root cause: 当前执行环境的目录 ACL / 沙箱写入边界，非播放器媒体故障。
- Fix: 测试数据写入项目内已忽略的 `.local/`；环境安装使用受控授权。
- Prevention: 将本地生成样片、错误文件和报告放在可写且被 Git 忽略的目录；不把临时文件权限失败报告成解码失败。

## LESSON-20261112-qt-teardown：Qt 验证须检查原生进程退出码

- Date: 2026-11-12
- Tags: qt, validation, reports
- Applicable scenarios: 一个进程内重复创建原生视频窗口。
- Severity: medium
- Source: P0.2 集成测试显示 OK 但进程退出码为 Windows 原生异常。
- Problem: 只看断言结果会漏报退出时的崩溃；报告构建又因 `Path.with_suffix` 将阶段名中的点当扩展名而覆盖旧文件。
- Root cause: 测试窗口未显式销毁，Qt 对象留到 Python 退出；多点文件名不能用替换扩展名拼接新扩展名。
- Fix: teardown 显式 deleteLater 并派发 DeferredDelete；报告用完整文件名追加扩展名。
- Prevention: 同时检查断言与子进程退出码；每次报告检查带阶段、分支、时间戳的 raw / MD 成对存在。

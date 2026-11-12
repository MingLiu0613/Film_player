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

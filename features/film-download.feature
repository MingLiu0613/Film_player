Feature: 从任意 PowerShell 目录下载比赛
  Scenario: 预检磁力链接
    Given 当前目录在项目外
    When 执行 nba-film-download 并传入单引号包裹的完整磁力链接和 --dry-run
    Then 显示 filmroom 下的目标目录和哈希且不启动下载

  Scenario: 无效链接
    When 传入无效磁力链接
    Then 显示错误并以非零状态退出且不启动下载

  Scenario: 后台下载或续传
    When 传入有效磁力链接且预检通过
    Then 由现有下载器启动或复用任务并显示运行状态、进度和错误日志状态
    And 首次观察期间发现剩余数据超过可用空间时请求停止

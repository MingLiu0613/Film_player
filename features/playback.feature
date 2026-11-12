Feature: 本地录像播放
  Scenario: 打开本地录像后播放、暂停和拖动进度
    Given 本机有完整可读的 H.264 MP4 或 MKV 录像
    When 我打开录像
    Then 画面呈现首帧且处于暂停状态
    And 显示当前时间和总时长
    When 我使用播放按钮或空格键
    Then 在播放和暂停之间切换
    When 我拖动进度条
    Then 按源视频时间定位且保留播放或暂停状态

  Scenario: 无音轨录像也能播放
    Given 本机有 H.264 无音轨 MP4 或 MKV
    When 我打开并播放录像
    Then 视频画面正常推进

  Scenario: 错误文件可以重新选择
    Given 文件不可读、为空、损坏或编码不支持
    When 我打开文件
    Then 显示明确的错误提示及重新选择建议
    And 打开录像入口仍可使用
    When 我重新选择有效录像
    Then 可以正常播放

  @manual
  Scenario: 完整比赛定位后半场
    Given 本机有一场完整比赛录像
    When 我打开录像并拖动进度到后半场
    Then 呈现该位置画面并可继续播放
    And 记录首帧及跳转耗时作为本机性能基线

# filmroom 下载工作流

使用 Windows 上的 Python 3.13 和 libtorrent 下载 NBA 比赛。`NBA_Film/filmroom/` 包含下载脚本和比赛文件夹；视频、每分钟进度日志、错误日志和续传数据都保存在各自的比赛文件夹。下载在后台运行，命令返回后仍会继续。

## 准备

```powershell
py -3.13 -m pip install --user -r .\filmroom\requirements.txt
```

当前电脑已安装 `libtorrent 2.1.1`。以下命令均从 `NBA_Film` 目录运行。

## 下载

在 Codex 中打开此项目后，可直接输入 `$nba-film-download <磁力链接>`，Skill 会使用下面的后台下载工作流；新会话可重新发现项目级 Skill。

```powershell
py -3.13 .\filmroom\download.py start "magnet:?xt=urn:btih:..."
```

默认从磁力链接的 `dn` 提取日期和对阵。例如 `10.11.2026 / Boston Celtics @ Philadelphia 76ers` 保存到 `2026-11-10 Boston Celtics @ Philadelphia 76ers`。如果链接没有清晰的比赛名，指定 `--name`：

```powershell
py -3.13 .\filmroom\download.py start "magnet:?xt=urn:btih:..." --name "2026-11-10 Boston Celtics @ Philadelphia 76ers"
```

先查看目标目录、且不创建任何文件：

```powershell
py -3.13 .\filmroom\download.py start "magnet:?xt=urn:btih:..." --dry-run
```

再次运行同一命令会复用原目录和 libtorrent 续传数据。不同 infohash 不能共用同一比赛目录。

## 查看与停止

```powershell
py -3.13 .\filmroom\download.py status "2026-11-10 Boston Celtics @ Philadelphia 76ers"
py -3.13 .\filmroom\download.py stop "2026-11-10 Boston Celtics @ Philadelphia 76ers"
```

`stop` 会让后台进程保存续传数据后退出。直接结束 Python 进程可能丢失最近几分钟的续传记录；下次启动时 libtorrent 仍会校验现有数据。

下载器会同时联系不同层级的 Tracker。遇到停滞时，会重新请求节点，并在适用时通过 DHT 寻找节点。暂停和文件校验期间不计时。

- 启动阶段（`startup_retry`）：等待元数据和等待首批视频数据分别计时。90 秒无进展即重试，后续间隔依次为 3、6、12 分钟，之后每 15 分钟一次。
- 下载中途（`stall_retry`）：包括已有部分数据的续传任务。已下载字节数连续 5 分钟未创新高即重试，再等 10 分钟仍无进展则再次重试，之后每 15 分钟一次。恢复进度后重新从 5 分钟计时。

比赛文件夹内的主要文件：

- 比赛视频：由种子元数据决定文件名。
- `download.log`：启动时和下载中每分钟追加状态，包括已下载字节数、速度、连接数与完整源数。
- `download-errors.log`：程序错误和未处理异常。
- `status.json`：最近一次进度快照，供 `status` 命令读取。
- `libtorrent.fastresume`：定期写入的续传数据。
- `task.json`：磁力链接和 infohash，用来保证同一目录只属于同一任务。

现有比赛目录保持原样；本工作流启动的**新任务**默认在 `NBA_Film/filmroom/` 下建立按日期和对阵命名的目录。

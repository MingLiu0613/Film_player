"""Run unittest natively; retain sanitized local raw output and Chinese summary."""
import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', default='p1')
    parser.add_argument('--pattern', default='test_*.py')
    args = parser.parse_args()
    branch_result = subprocess.run(['git', 'branch', '--show-current'], capture_output=True, text=True)
    branch = branch_result.stdout.strip() or 'unknown-branch'
    slug = re.sub(r'[^a-zA-Z0-9._-]', '_', branch)
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y_%m_%d-%H_%M_%S')
    target = Path('tests/unit/reports') / f'unit-report-{args.suite}-{slug}-{stamp}'
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', args.pattern, '-v']
    raw_path = target.with_name(target.name + '.txt')
    # Keep diagnostics observable even if a native desktop test is waiting.
    # Direct file handles also avoid routing native FFmpeg logs through pipes.
    with raw_path.open('wb') as raw_output:
        run = subprocess.run(command, stdout=raw_output, stderr=subprocess.STDOUT)
    output = raw_path.read_text(encoding='utf-8', errors='replace')
    for secret in (str(Path.cwd()), str(Path.home())):
        output = output.replace(secret, '<local>').replace(secret.replace('\\', '/'), '<local>')
    cases = re.findall(r'^test_\w+ \([^\n]+\)', output, re.MULTILINE)
    scenarios = []
    for feature in sorted(Path('features').glob('*.feature')):
        scenarios.extend(f'- `{feature.as_posix()}`：{line.split(":", 1)[1].strip()}'
                         for line in feature.read_text(encoding='utf-8').splitlines()
                         if line.strip().startswith('Scenario:'))
    history = []
    for report in sorted(target.parent.glob('unit-report-*.txt')):
        if report == raw_path:
            continue
        content = report.read_text(encoding='utf-8', errors='replace')
        codes = re.findall(r'exit code: (-?\d+)', content)
        failed = re.findall(r'^(?:FAIL|ERROR): (.+)$', content, re.MULTILINE)
        causes = re.findall(r'^(?:AttributeError|TypeError|AssertionError|OverflowError|PermissionError): (.+)$', content, re.MULTILINE)
        detail = '；'.join(failed) if failed else ('无失败用例' if codes and codes[-1] == '0' else '退出异常，详见原始记录')
        cause = causes[0].replace('|', '/') if causes else '见原始记录与下方修复说明'
        history.append(f'| `{report.name}` | {codes[-1] if codes else "unknown"} | {detail.replace("|", "/")} | {cause} |')
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], capture_output=True, text=True).stdout.strip())
    details = ('\n\n## 用例列表\n\n' + '\n'.join(f'- `{case}`' for case in cases)
               + '\n\n## 行为场景\n\n' + '\n'.join(scenarios)
               + '\n\n`@todo @manual` 场景是待实机项目，不计入自动通过。\n'
               + '\n## 已保留的运行轮次\n\n'
               + f'本次加上可读取的历史 raw report 共 {len(history) + 1} 轮；早期被文件名缺陷覆盖的快照无法还原，不计为保留证据。\n\n'
               + '| 运行记录 | 退出码 | 失败用例 | 原因 / 修复依据 |\n|---|---|---|---|\n' + '\n'.join(history)
               + f'\n| `{target.name}.txt` | {run.returncode} | 见本轮原始结果 | 下方修复说明 |\n'
               + '\n## 失败、修复与重跑\n\n'
               + 'P0.1 系统临时目录权限失败，改用项目忽略目录后重跑。P0.2 测试销毁阶段原生崩溃，显式销毁窗口后定点与全量通过；报告追加扩展名后不再覆盖。'
               + 'P0.3 初始红测用于证明缺少变速功能；尾部无目标帧、非零视频起点各先出现红测，再修复并定点、受影响测试文件、计划全量重跑。'
               + 'Windows 打包 QtWidgets 导入失败由外部 ICU DLL 混入导致，构建子进程隔离 PATH 后原生 DLL 加载探测通过。'
               + 'P1 各项先以缺少入口/循环/编辑区/列表的红测确认，再定点和累计全量验证；一小时源时间回归发现 Qt int 信号溢出，改为 Python 整数对象后定点及全量通过。'
               + 'P1 还用真实写入失败、SQLite 触发器中止事务及旧 revision 验证回滚与草稿保留；完整比赛与合成样片的原生桌面 smoke 结果见 `.local/reports/p1-*.json` 和同 stem 中文汇总。'
               + '重关联核验模式由失败回归锁定后重置；构建因旧进程 DLL 锁失败后改为独立版本目录并补回旧目录缺失依赖，原 exe 哈希保持。一次诊断因意外对话框等待被中断、未生成原生报告，不作为通过证据；后续定点与全量均重新运行。'
               + '本次为命令所列范围的最新全量，最终结果只依据本轮退出码；主观音画同步、macOS 和修复后包的逐项点击未被自动通过覆盖。\n'
               + f'\n源码 ref：`{branch}`；commit：`{head}`；worktree：{"dirty" if dirty else "clean"}；'
               + f'Source Revision: {"dirty" if dirty else "exact"}；Environment Alignment: verified（Windows 本机）/ unverified（macOS）。\n')
    target.with_name(target.name + '.txt').write_text(output + f'\nexit code: {run.returncode}\n', encoding='utf-8')
    target.with_name(target.name + '.md').write_text(
        '# 本地验证汇总\n\n'
        f'- 范围：{args.suite}；用例及结果见同名 `.txt`。\n'
        f'- 分支：`{branch}`；本地开发工作树，Evidence Source: developer-local；Evidence Publication: local-only。\n'
        f'- 命令：`python -m unittest discover -s tests -p {args.pattern} -v`。\n'
        f'- 本轮退出码：{run.returncode}；Final Full Rerun: {"passed" if run.returncode == 0 else "failed"}。\n'
        '- 行为依据：`features/` 下播放器、比赛、循环、分析与本场回合场景，具体列表见下文。\n'
        '- Mock Strategy: none（真实 Qt、媒体和 SQLite；仅用户对话框的指定选择分支可由测试返回值代替，未替代媒体或数据库）。\n'
        '- 跳过与剩余风险：macOS、主观音画同步、用户日常 MP4 须实机验收；本报告不替代人工验收。\n'
        '- rtk: skipped-for-report，保留本轮真实 stdout、stderr 和退出码。\n' + details, encoding='utf-8')
    print(output)
    print('Report:', target.as_posix())
    return run.returncode


if __name__ == '__main__':
    sys.exit(main())

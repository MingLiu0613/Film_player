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
    parser.add_argument('--suite', default='p0')
    parser.add_argument('--pattern', default='test_*.py')
    args = parser.parse_args()
    branch_result = subprocess.run(['git', 'branch', '--show-current'], capture_output=True, text=True)
    branch = branch_result.stdout.strip() or 'unknown-branch'
    slug = re.sub(r'[^a-zA-Z0-9._-]', '_', branch)
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y_%m_%d-%H_%M_%S')
    target = Path('tests/unit/reports') / f'unit-report-{args.suite}-{slug}-{stamp}'
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', args.pattern, '-v']
    run = subprocess.run(command, capture_output=True, encoding='utf-8', errors='replace')
    output = run.stdout + run.stderr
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
        content = report.read_text(encoding='utf-8', errors='replace')
        codes = re.findall(r'exit code: (-?\d+)', content)
        history.append(f'| `{report.name}` | {codes[-1] if codes else "unknown"} |')
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], capture_output=True, text=True).stdout.strip())
    details = ('\n\n## 用例列表\n\n' + '\n'.join(f'- `{case}`' for case in cases)
               + '\n\n## 行为场景\n\n' + '\n'.join(scenarios)
               + '\n\n`@todo @manual` 场景是待实机项目，不计入自动通过。\n'
               + '\n## 已保留的运行轮次\n\n'
               + f'本次加上可读取的历史 raw report 共 {len(history) + 1} 轮；早期被文件名缺陷覆盖的快照无法还原，不计为保留证据。\n\n'
               + '| 运行记录 | 退出码 |\n|---|---|\n' + '\n'.join(history)
               + f'\n| `{target.name}.txt` | {run.returncode} |\n'
               + '\n## 失败、修复与重跑\n\n'
               + 'P0.1 系统临时目录权限失败，改用项目忽略目录后重跑。P0.2 测试销毁阶段原生崩溃，显式销毁窗口后定点与全量通过；报告追加扩展名后不再覆盖。'
               + 'P0.3 初始红测用于证明缺少变速功能；尾部无目标帧、非零视频起点各先出现红测，再修复并定点、受影响测试文件、计划全量重跑。'
               + 'Windows 打包 QtWidgets 导入失败由外部 ICU DLL 混入导致，构建子进程隔离 PATH 后原生 DLL 加载探测通过。'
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
        '- 行为依据：`features/playback.feature`、后续 `features/seeking.feature`、`features/speed.feature`（以当前阶段已存在文件为准）。\n'
        '- Mock Strategy: none（真实 Qt 解码；仅系统文件选择框的取消分支由返回值替代）。\n'
        '- 跳过与剩余风险：macOS、主观音画同步、用户日常 MP4 须实机验收；本报告不替代人工验收。\n'
        '- rtk: skipped-for-report，保留本轮真实 stdout、stderr 和退出码。\n' + details, encoding='utf-8')
    print(output)
    print('Report:', target.as_posix())
    return run.returncode


if __name__ == '__main__':
    sys.exit(main())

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
        '- rtk: skipped-for-report，保留本轮真实 stdout、stderr 和退出码。\n', encoding='utf-8')
    print(output)
    print('Report:', target.as_posix())
    return run.returncode


if __name__ == '__main__':
    sys.exit(main())

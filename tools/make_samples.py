"""Generate local-only H.264 fixtures. Requires ffmpeg on PATH."""
import subprocess
from pathlib import Path


def main():
    folder = Path('.local/samples')
    folder.mkdir(parents=True, exist_ok=True)
    for container in ('mp4', 'mkv'):
        for audio in (True, False):
            target = folder / f'h264-{ "aac" if audio else "silent"}.{container}'
            command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                       '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30']
            if audio:
                command += ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000']
            command += ['-t', '130', '-c:v', 'libx264', '-preset', 'ultrafast',
                        '-pix_fmt', 'yuv420p', '-g', '30']
            command += ['-c:a', 'aac', '-b:a', '96k'] if audio else ['-an']
            subprocess.run(command + [str(target)], check=True)
            print(target.name, flush=True)
    for container in ('mkv', 'mp4'):
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                        '-itsoffset', '2', '-i', str(folder / 'h264-silent.mp4'),
                        '-i', str(folder / 'h264-aac.mp4'), '-map', '0:v', '-map', '1:a',
                        '-c', 'copy', '-t', '8', str(folder / f'offset.{container}')], check=True)
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi',
                    '-i', 'color=size=160x90:rate=1', '-t', '3700', '-c:v', 'libx264',
                    '-preset', 'ultrafast', '-g', '1', '-an', str(folder / 'long-silent.mkv')], check=True)


if __name__ == '__main__':
    main()

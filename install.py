#!/usr/bin/env python3
"""Install PrintCost in Downloads and register the zsh command filament."""
from pathlib import Path
import datetime
import shutil
import subprocess
import sys

FILES = ('print_cost.py', 'requirements.txt', 'PrintCost.command', 'README.txt',
         'test_print_cost.py', 'install.py', 'install.command', '.gitignore')
START = '# >>> filament command >>>'
END = '# <<< filament command <<<'


def install(source, destination, rc):
    if sys.version_info < (3, 9):
        raise RuntimeError('Python 3.9 or newer is required.')
    for name in FILES:
        if not (source / name).is_file():
            raise RuntimeError('Missing project file: ' + name)
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup = destination / ('backup-' + stamp)
    if source.resolve() != destination.resolve():
        for name in FILES:
            target = destination / name
            if target.exists():
                backup.mkdir(exist_ok=True)
                shutil.copy2(target, backup / name)
            temporary = destination / ('.' + name + '.new')
            shutil.copy2(source / name, temporary)
            temporary.replace(target)
    python = destination / '.venv/bin/python'
    if not python.exists():
        subprocess.run([sys.executable, '-m', 'venv', str(destination / '.venv')], check=True)
    subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(destination / 'requirements.txt')], check=True)
    (destination / 'PrintCost.command').chmod(0o755)
    (destination / 'install.command').chmod(0o755)
    original = rc.read_text() if rc.exists() else ''
    if (START in original) != (END in original):
        raise RuntimeError('An incomplete filament block exists in ' + str(rc))
    if START in original:
        before, rest = original.split(START, 1)
        _, after = rest.split(END, 1)
        original_without_block = before.rstrip('\n') + '\n' + after.lstrip('\n')
    else:
        original_without_block = original
    block = '''# >>> filament command >>>
unalias filament 2>/dev/null
filament() {
    "$HOME/Downloads/PrintCost/.venv/bin/python" "$HOME/Downloads/PrintCost/print_cost.py" "$@"
}
# <<< filament command <<<
'''
    updated = original_without_block.rstrip('\n') + '\n\n' + block
    if updated != original:
        if rc.exists():
            backup.mkdir(exist_ok=True)
            shutil.copy2(rc, backup / 'zshrc.before-filament')
        rc.parent.mkdir(parents=True, exist_ok=True)
        rc.write_text(updated)
    print('Installed in ' + str(destination))
    print('Open a new Terminal window, then type: filament')
    print('Or run now: source ~/.zshrc && filament')


if __name__ == '__main__':
    try:
        import os
        rc_folder = Path(os.environ.get('ZDOTDIR', str(Path.home())))
        install(Path(__file__).resolve().parent, Path.home() / 'Downloads/PrintCost', rc_folder / '.zshrc')
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit('Installation failed: ' + str(exc))

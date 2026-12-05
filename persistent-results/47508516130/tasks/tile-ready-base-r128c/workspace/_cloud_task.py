from pathlib import Path
exec(compile(Path('worker.py').read_text(encoding='utf-8'), 'worker.py', 'exec'))

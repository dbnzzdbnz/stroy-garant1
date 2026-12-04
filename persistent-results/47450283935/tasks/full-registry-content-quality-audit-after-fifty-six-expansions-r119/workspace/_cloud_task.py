from pathlib import Path
exec(compile(Path('audit.py').read_text(encoding='utf-8'), 'audit.py', 'exec'))

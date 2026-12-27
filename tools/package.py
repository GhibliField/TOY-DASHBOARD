import zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
target=root/'dist'
target.mkdir(exist_ok=True)
with zipfile.ZipFile(target/'TOY-DASHBOARD-Windows.zip','w',zipfile.ZIP_DEFLATED) as out:
    files=[root/name for name in ['install.cmd','start.cmd','backup.cmd','stop.cmd','AGENTS.md','requirements.txt','pyproject.toml','.gitignore']]
    for d in ['server','native','services','assets','web','docs','tests','tools']:
        files.extend(p for p in (root/d).rglob('*') if p.is_file() and 'preview' not in p.parts and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.log'))
    for p in files:
        out.write(p,'TOY-DASHBOARD/'+p.relative_to(root).as_posix())
with zipfile.ZipFile(target/'TOY-DASHBOARD-Windows.zip') as pack:
    assert not pack.testzip()
    members={Path(name).relative_to(Path(name).parts[0]).as_posix() for name in pack.namelist()}
    assert {'web/display/index.html','web/display/app.js','web/display/weather.js',
            'web/admin/admin.js','start.cmd','backup.cmd','install.cmd','assets/cards.csv'} <= members
    assert not any(part in ('data','backups','.venv') for name in members for part in Path(name).parts)
    assert 'services/redraw.py' not in members
    print(len(pack.namelist()),'files')

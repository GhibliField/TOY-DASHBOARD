"""Run after stopping the service. Restore only to a new directory."""
import sys,zipfile,shutil,datetime,sqlite3,tempfile,json
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[1]

def allowed(name):
    path=PurePosixPath(name)
    return (not any(c in name for c in ('\\',':')) and '..' not in path.parts and
            (name in ('board.sqlite','cards.csv','cards.bak') or
             (len(path.parts)==2 and path.parts[0] in ('images','lyrics','cache') and not name.endswith('.tmp'))))

def backup(folder,dest):
    if not all((folder/p).exists() for p in ('board.sqlite','cards.csv')):
        raise ValueError('请先初始化看板')
    if any((folder/('board.sqlite'+s)).exists() for s in ('-wal','-journal')):
        raise ValueError('数据库仍有日志，请先正常启动并停机再备份')
    verify(folder)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='backup-') as staging:
        tmp=Path(staging)/'backup.zip'
        with zipfile.ZipFile(tmp,'x',zipfile.ZIP_DEFLATED) as out:
            for p in folder.rglob('*'):
                name=p.relative_to(folder).as_posix()
                if p.is_file() and allowed(name) and p.resolve().is_relative_to(folder.resolve()):
                    out.write(p,name)
        with zipfile.ZipFile(tmp) as check:
            if check.testzip():
                raise ValueError('备份校验失败')
        if dest.exists():
            raise FileExistsError(dest)
        tmp.rename(dest)

def restore(src,folder):
    if folder.exists():
        raise ValueError('目标 data 已存在，请先停机并另存旧目录')
    with zipfile.ZipFile(src) as archive:
        names=archive.namelist()
        if (not {'board.sqlite','cards.csv'}<=set(names)
            or not all(allowed(n) and PurePosixPath(n).as_posix()==n for n in names)
            or len({n.casefold() for n in names})!=len(names) or archive.testzip()):
            raise ValueError('备份格式错误')
        # Validate the whole bundle before publishing a directory the service can see.
        with tempfile.TemporaryDirectory(dir=folder.parent,prefix='restore-') as staging:
            temp=Path(staging)/'data'
            temp.mkdir()
            for name in names:
                dest=temp/name
                if not dest.resolve().is_relative_to(temp.resolve()):
                    raise ValueError('路径错误')
                dest.parent.mkdir(exist_ok=True)
                with archive.open(name) as source,dest.open('xb') as output:
                    shutil.copyfileobj(source,output)
            verify(temp)
            temp.rename(folder)

def verify(folder):
    from services.library import validate
    validate((folder/'cards.csv').read_bytes())
    db=sqlite3.connect((folder/'board.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    try:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('备份数据库完整性检查失败')
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone():
            db.execute('SELECT k,day,status,task,created,original FROM jobs LIMIT 0')
        row=db.execute("SELECT v FROM kv WHERE k='settings'").fetchone()
        if row:
            cfg=json.loads(row[0])
            if not isinstance(cfg,dict) or type(cfg.get('effects',True)) is not bool:
                raise ValueError('备份设置格式错误')
            for field in ('pause','photo','card'):
                value=cfg.get(field,1)
                if type(value)!=int or not 1<=value<=86400:
                    raise ValueError('备份计时设置无效')
    except sqlite3.Error as exc:
        raise ValueError('备份数据库损坏或版本不匹配') from exc
    finally:
        db.close()

if __name__=='__main__':
    if len(sys.argv)>1:
        restore(Path(sys.argv[1]),ROOT/'data')
        print('Restored')
    else:
        target=ROOT/datetime.datetime.now().strftime('backup-%Y%m%d-%H%M%S.zip')
        backup(ROOT/'data',target)
        print(target)

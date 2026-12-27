"""Generate locally by default. Explicit install/remove edits only our own entries."""
import argparse
import datetime
import json
from pathlib import Path
import uuid
from native.buddy import EVENTS

ROOT=Path(__file__).resolve().parents[1]


def hooks(root):
    python=(root/'.venv/Scripts/python.exe').as_posix()
    script=(root/'native/buddy.py').as_posix()
    if any(c in python+script for c in '"$%`!'):
        raise ValueError('Hook 安装路径包含 shell 特殊字符')
    result={}
    for name in [*EVENTS,'Notification']:
        cmd=f'"{python}" "{script}" {name}'
        group={'hooks':[dict(type='command',command=cmd,timeout=5)]}
        if name in ('PreToolUse','PostToolUse','PermissionRequest','Notification'):
            group['matcher']='.*'
        result[name]=[group]
    return result


def change(path, root, install):
    before=path.read_bytes()
    settings=json.loads(before.decode('utf-8-sig'))
    if install and settings.get('disableAllHooks'):
        raise ValueError('客户端已禁用 Hook，未修改')
    current=settings.setdefault('hooks',{})
    if not isinstance(current,dict):
        raise ValueError('未知 Hook 配置格式')
    changed=False
    for name,groups in hooks(root).items():
        existing=current.get(name,[])
        if not isinstance(existing,list):
            raise ValueError('未知 Hook 事件格式')
        own=groups[0]
        if install and own not in existing:
            current[name]=existing+[own]
            changed=True
        elif not install and own in existing:
            existing.remove(own)
            if not existing:
                del current[name]
            changed=True
    if not changed:
        return
    if not current:
        settings.pop('hooks',None)
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup=path.with_name('settings.toy-'+stamp+'.bak')
    with backup.open('xb') as output:
        output.write(before)
    tmp=path.with_name('settings.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(settings,ensure_ascii=False,indent=2),encoding='utf8')
        if path.read_bytes()!=before:
            raise RuntimeError('配置刚被修改，未覆盖，请重试')
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return backup


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',nargs='?',choices=['generate','install','remove'],default='generate')
    action=parser.parse_args().action
    if action=='generate':
        folder=ROOT/'data'
        folder.mkdir(exist_ok=True)
        (folder/'hooks.json').write_text(json.dumps({'hooks':hooks(ROOT)},ensure_ascii=False,indent=2),encoding='utf8')
        print('data/hooks.json')
    else:
        path=Path.home()/'.workbuddy/settings.json'
        print(change(path,ROOT,action=='install') or 'No change')

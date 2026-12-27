"""WorkBuddy command hook. Never persist stdin or forward task text."""
import hashlib, json, re, sys, time, uuid
from pathlib import Path

EVENTS={'SessionStart':'空闲','UserPromptSubmit':'执行中','PreToolUse':'执行中',
        'PostToolUse':'执行中','PermissionRequest':'等待确认','StopFailure':'异常',
        'SessionEnd':'状态未知','Stop':'已完成'}

def record(data):
    if not isinstance(data,dict):
        return
    kind=data.get('hook_event_name')
    if not isinstance(kind,str):
        return
    state=EVENTS.get(kind)
    if kind=='Notification' and data.get('notification_type')=='permission_prompt':
        state='等待确认'
    sid=data.get('session_id')
    if not state or not sid:
        return
    reason=str(data.get('stop_reason') or '').casefold()
    if kind=='Stop' and (data.get('error') or data.get('interrupted') or
                         reason in ('abort','aborted','error','cancelled','canceled','interrupt','interrupted','failed','failure','timeout')):
        state='异常'
    def digest(value):
        return hashlib.sha256(str(value).encode()).hexdigest()
    turn=data.get('generation_id')
    return dict(sid=digest(sid),turn=digest(turn) if turn else None,
                state=state,at=time.time(),start=kind=='UserPromptSubmit')

def write(event):
    if event:
        folder=Path(__file__).resolve().parents[1]/'data'/'events'
        folder.mkdir(exist_ok=True,parents=True)
        path=folder/(str(time.time_ns())+uuid.uuid4().hex+'.tmp')
        path.write_text(json.dumps(event))
        path.replace(path.with_suffix('.json'))

class Buddy:
    def __init__(self,b):
        self.b=b
        self.last=None
        self.notice=None
        self.folder=b.folder/'events'
        self.folder.mkdir(exist_ok=True)

    def apply(self,e):
        # Only persist the hook's narrow schema, even for external queue files.
        if not isinstance(e,dict):
            return
        sid,turn,at=e.get('sid'),e.get('turn'),e.get('at')
        if (not isinstance(sid,str) or not re.fullmatch('[a-f0-9]{64}',sid)
            or turn is not None and (not isinstance(turn,str) or not re.fullmatch('[a-f0-9]{64}',turn))
            or type(at) not in (float,int) or not 0<at<=time.time()+60
            or type(e.get('start')) is not bool or e.get('state') not in EVENTS.values()):
            return
        e=dict(sid=sid,turn=turn,at=at,start=e['start'],state=e['state'])
        k='buddy:'+e['sid']
        prev=self.b.get(k,{})
        if e['at']<=prev.get('at',0):
            return
        # Some versions only supply generation_id on submit and stop.
        if e['state'] in ('空闲','状态未知'):
            e['turn']=None
        elif e['start']:
            if turn and turn==prev.get('turn'):
                return
            if turn and self.b.get('turn:'+sid+':'+turn):
                return
        else:
            if turn and prev.get('turn') and prev['turn']!=turn:
                return
            e['turn']=turn or prev.get('turn')
            if e['turn'] and self.b.get('turn:'+sid+':'+e['turn']):
                return
        if prev.get('turn') and (e['start'] or e['state'] in ('空闲','状态未知','已完成','异常')):
            self.b.put('turn:'+sid+':'+prev['turn'],True)
        active=e['start'] or prev.get('active',False)
        if e['state']=='已完成':
            if not active:
                return
            self.notice=e['at']
        e['active']=active and e['state'] in ('执行中','等待确认')
        self.b.put(k,e)
        self.last=e

    def poll(self):
        for path in sorted(self.folder.glob('*.json')):
            try:
                self.apply(json.loads(path.read_text(encoding='utf-8')))
                path.unlink()
            except (ValueError,RecursionError):
                # Ignore corrupt records without repeatedly parsing them.
                try:
                    path.replace(path.with_suffix('.invalid'))
                except OSError:
                    pass
            except OSError:
                continue
        if not self.last:
            return '状态未知'
        if time.time()-self.last['at']>900:
            if self.last['state']=='等待确认':
                import psutil
                try:
                    for proc in psutil.process_iter(['name','create_time']):
                        name=(proc.info.get('name') or '').lower()
                        started=proc.info.get('create_time')
                        if 'workbuddy' in name and started and started<=self.last['at']:
                            return '等待确认'
                except (OSError,psutil.Error):
                    return '状态未知'
            return '状态未知'
        return self.last['state']

if __name__=='__main__':
    try:
        payload=json.loads(sys.stdin.buffer.read())
        if isinstance(payload,dict) and len(sys.argv)==2:
            payload.setdefault('hook_event_name',sys.argv[1])
        write(record(payload))
    except (ValueError,OSError,RecursionError):
        # A dashboard outage must not prevent the user's action in WorkBuddy.
        pass

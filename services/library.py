import csv, hashlib, io, os, shutil, unicodedata
from PIL import Image
from server.core import ROOT

def inspect_csv(raw):
    if len(raw)>4000000:
        raise ValueError('CSV 超过 4 MB')
    try:
        reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    except UnicodeError:
        raise ValueError('需要 UTF-8 CSV')
    seen=set()
    rows=[]
    errors=[]
    duplicates=[]
    try:
        for row in reader:
            n=reader.line_num
            if len(row)!=2 or not all(v.strip() and '\0' not in v for v in row) or len(row[0])>32 or len(row[1])>500:
                errors.append(f'第 {n} 行需要两列，分类 1–32 字，正文 1–500 字')
                continue
            key=''.join(unicodedata.normalize('NFKC',row[1]).casefold().split())
            if key in seen:
                duplicates.append(n)
                continue
            rows.append(row)
            seen.add(key)
    except csv.Error:
        raise ValueError(f'第 {reader.line_num} 行 CSV 格式错误')
    return rows,duplicates,errors


def validate(raw):
    rows,duplicates,errors=inspect_csv(raw)
    if errors:
        raise ValueError(errors[0])
    if duplicates:
        raise ValueError(f'第 {duplicates[0]} 行正文重复')
    return rows

def check_image(raw):
    if len(raw)>12*1024**2:
        raise ValueError('图片上限 12 MB')
    try:
        with Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP']) as im:
            if im.width*im.height>24000000 or getattr(im,'is_animated',False):
                raise ValueError()
            im.load()
            return im.format.lower()
    except Exception:
        raise ValueError('仅支持有效静态 JPEG / PNG / WebP，最多 2400 万像素')

class Library:
    def __init__(self,b):
        self.b=b
        self.path=b.folder/'cards.csv'
        self.folder=b.folder/'images'
        self.folder.mkdir(exist_ok=True)
        if not b.get('initialized'):
            if not self.path.exists():
                shutil.copy(ROOT/'assets/cards.csv',self.path)
            if not list(self.folder.iterdir()):
                for path in sorted((ROOT/'assets/images').glob('*.jpg')):
                    self.add(path.read_bytes())
            b.put('initialized',True)
        self.rows=validate(self.path.read_bytes())
        self.images={p.stem:p for p in sorted(self.folder.iterdir()) if p.suffix in ('.jpeg','.png','.webp')}

    def add(self,raw):
        fmt=check_image(raw)
        key=hashlib.sha256(raw).hexdigest()
        path=self.folder/(key+'.'+fmt)
        if path.exists():
            raise ValueError('图片已存在')
        tmp=path.with_suffix('.tmp')
        tmp.write_bytes(raw)
        tmp.replace(path)
        if hasattr(self,'images'):
            self.images[key]=path
        self.b.wake.set()

    def save(self,rows):
        out=io.StringIO(newline='')
        csv.writer(out).writerows(rows)
        raw=out.getvalue().encode('utf-8-sig')
        checked=validate(raw)
        tmp=self.path.with_suffix('.tmp')
        tmp.write_bytes(raw)
        shutil.copyfile(self.path,self.path.with_suffix('.bak'))
        tmp.replace(self.path)
        self.rows=checked
        self.b.wake.set()

class Rotation:
    """One server clock per collection. Preserve the current item across edits."""
    def __init__(self):
        self.current = None
        self.index = 0
        self.deadline = None
        self.interval = None

    def sample(self, items, seconds, now):
        if not items:
            self.current = self.deadline = None
            self.index = 0
            return None, 0
        if self.current not in items:
            self.index %= len(items)
            self.deadline = now + seconds
        else:
            self.index = items.index(self.current)
        if self.interval != seconds:
            self.interval = seconds
            self.deadline = now + seconds
        if now >= self.deadline:
            steps = 1 + int((now - self.deadline) // seconds)
            self.index = (self.index + steps) % len(items)
            self.deadline += steps * seconds
        self.current = items[self.index]
        return self.current, self.deadline - now


class Slides:
    def __init__(self, b):
        self.b = b
        self.photos = Rotation()
        self.cards = Rotation()

    def view(self, now):
        images = list(self.b.lib.images)
        image, photo_left = self.photos.sample(images, self.b.cfg['photo'], now)
        card, card_left = self.cards.sample(self.b.lib.rows, self.b.cfg['card'], now)
        return dict(image=image or '', card=card or [], count=len(images),
                    index=self.photos.index, photo_left=photo_left, card_left=card_left)

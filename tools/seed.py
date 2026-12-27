import csv, json, random, re, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor, ImageFilter
import math
rng=random.Random(246)
rows={}
def add(k,v,src):
    key=re.sub(r'\W','',v.split(' ——')[0])
    if key and not any(key in old or old in key for old in rows):
        rows[key]=(k,v,src)

sources=['https://xinwen.bjd.com.cn/content/s6752b5d0e4b0840b5f9ed908.html',
'https://www.anthropic.com/research/claude-code-best-practices',
'https://support.microsoft.com/en-us/accessibility/windows/keyboard-shortcuts-in-windows']
for i,group in enumerate(['''周一的班味，周五的咖啡也盖不住。
今天的松弛感，是闹钟响了我还能翻个身。
猫一翻肚皮，我就被硬控了三分钟。
出门倒个垃圾，水灵灵地走了一万步。
楼下吃碗面再看场日落，city 不 city？
小孩哥负责解题，我负责在一旁点头。
小小早起，拿下！现在可以睡回笼觉了。
古希腊掌管找不到钥匙的神，住在我家门口。
已读乱回：你问我忙吗，我说少冰。
带着一点偷感，去冰箱看了第四次。''',
'''请智能体先读关联文件，列出证据，再动手修改。
给智能体一个失败用例，让它修复后重跑同一条命令。
把项目的构建命令写进仓库说明，省掉每次重新探索的时间。
遇到界面偏差，给智能体一张目标截图和一张实际截图。
让智能体先画出数据从输入到保存的路径，找出检查缺失的位置。
给经常重复的操作写一个可复用命令，附上输入示例。
一次只让智能体验证一个假设，留下能复现的结果。
拆开调查和编码任务，把调查结论写进短文档再继续。
在任务描述里写出不能改动的文件，减少无关变更。
改完代码后，让智能体逐项解释差异里每处修改的用途。
让另一个独立会话读改动，专门寻找遗漏的边界条件。
给工具设置最小权限，涉及外部发布时保留人工确认。
把长日志缩到第一处报错和相邻几行，再补充触发命令。
用小样本先试一遍批量任务，核对输出再扩大范围。
把验收条件写成能执行的检查，让智能体提交运行结果。''',
'''按 Win + V 打开剪贴板历史，启用后就能找回刚才复制的段落。
用 Win + Shift + S 只截取屏幕上需要的区域。
按 Win + D 快速查看桌面，再按一次回到窗口。
用 Win + 左右方向键，将两份文档并排对照。
按 Win + E 直接打开文件资源管理器。
用 Win + Tab 查看所有桌面和打开的窗口。
按 Win + Ctrl + D，新建一个桌面放临时工作。
用 Win + Ctrl + 左右方向键切换虚拟桌面。
离开座位前按 Win + L 锁屏。
要找设置时，按 Win + I 直接打开。
选中文件后按 F2，马上开始重命名。
在资源管理器按 Alt + 上方向键回到上一级目录。
按 Ctrl + Shift + N 在当前文件夹新建目录。
按 Alt + Enter 查看所选文件的属性。
按 Win + 句号，可以直接输入表情符号。
按 Ctrl + Shift + Esc 快速打开任务管理器。
在资源管理器按 Alt + D，选中当前位置的路径。
整理文件时，按住 Ctrl 逐个点选不相邻的项目。
按住 Alt，反复按 Tab 可以轮流选择窗口。
放大屏幕细节时用 Win + 加号，结束时用 Win + Esc。''']):
    for v in group.splitlines():
        add(['网络梗','AI 智能体使用技巧','生活妙招'][i],v,sources[i])
base='https://github.com/chinese-poetry/chinese-poetry/blob/master/'
for chapter in json.loads(Path('tools/lunyu.json').read_text(encoding='utf8')):
    for p in chapter['paragraphs']:
        if re.fullmatch('(?:子|曾子|有子|子夏|子贡)曰：“[^“”]{10,52}”',p) and not re.search('女|死|杀|贱|鄙|夷|疾|刑|丧|矣夫|殇',p):
            add('名人名言',p+' ——《论语·'+chapter['chapter']+'》',base+'论语/lunyu.json')
poems=[]
for file in sorted(Path('tools').glob('poet.tang.*.json')):
    for poem in json.loads(file.read_text(encoding='utf8')):
        poems.append((poem,file.name))
rng.shuffle(poems)
for p,file in poems:
    if len(rows)>=540:
        break
    if len(p['title'])>16 or len(p['author'])>5 or p['author'] in ('佚名','無名氏','不詳') or re.search('[□〔〕？]',p['title']):
        continue
    for line in p['paragraphs']:
        if re.fullmatch(r'[\u4e00-\u9fff]{5,7}，[\u4e00-\u9fff]{5,7}。',line) and re.search('山|水|星|月|春|雲|海|風|花|雪|鳥|秋|雨|松|林|舟|竹',line) and not re.search('殺|血|死|墓|骨|鬼|屍|戰|賊|愁|哀|哭|淚|恨|病|兵|墳|葬|奴|妾|喪|胡人',line):
            add('名人名言',line+' ——'+p['author']+'《'+p['title']+'》',base+'全唐诗/'+file+'#'+p['id'])
            break
items=list(rows.values())
rng.shuffle(items)
assert len(items)>=500
for name,n in [('cards',2),('sources',3)]:
    with open('assets/'+name+'.csv','w',encoding='utf-8-sig',newline='') as out:
        csv.writer(out).writerows(row[:n] for row in items)
shutil.copy('tools/LICENSE','assets/chinese-poetry-LICENSE.txt')

# Original layered ink landscapes
def rgb(s): return ImageColor.getrgb('#'+s)
def mix(a,b,t): return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
w,h=1920,1080
for idx,palette in enumerate(['253e63 ea8980 ffe4aa 183148 091827','0c4049 69b2ac fff4c7 0d4c59 061d2b','211f46 8365a2 ffbeac 31224e 100f29','486a79 c2d7d5 ffe7ca 405065 152633','422637 cd604a ffb660 642c42 230f21','142e55 247996 96e3db 143353 080f24']):
    a,b,c,d,e=map(rgb,palette.split())
    im=Image.new('RGB',(w,h))
    g=ImageDraw.Draw(im)
    horizon=735
    for y in range(h):
        t=y/horizon if y<horizon else 1-(y-horizon)/440
        g.line((0,y,w,y),mix(a,b,t) if t<.5 else mix(mix(a,b,.5),c,(t-.5)*2))
    x0=1250 if idx%2==0 else 770
    for r in range(460,101,-4):
        ImageDraw.Draw(im,'RGBA').ellipse((x0-r,450-r,x0+r,450+r),(*c,3))
    g.ellipse((x0-103,347,x0+103,553),'#fff6d5')
    def ridge(y,scale):
        v=[rng.uniform(-1,1) for _ in range(130)]
        points=[]
        for x in range(w):
            delta=0
            for j in (500,225,100,43,18,8,3):
                i=x/j
                delta+=(v[int(i)%130]*(1-i%1)+v[(int(i)+1)%130]*(i%1))*j**.78
            points.append((x,int(y+delta*scale)))
        return points
    for layer in range(6):
        points=ridge(495+layer*47,1.35-.13*layer)
        color=mix(c,d,.24+.14*layer)
        g.polygon(points+[(w,850),(0,850)],color)
        if layer>=4:
            for x,y in points[::3]:
                z=rng.randrange(3,18)
                g.polygon([(x-3,y+4),(x,y-z),(x+3,y+4)],color)
    for y in range(horizon,h):
        t=(y-horizon)/(h-horizon)
        g.line((0,y,w,y),mix(mix(c,d,.45),d,t**.6))
        for _ in range(10):
            x=rng.gauss(x0,55+120*t)
            ImageDraw.Draw(im,'RGBA').line((x,y,x+rng.randrange(2,55),y),(*c,rng.randrange(8,125)))
    for side in (0,1):
        points=ridge(810,1)
        for x,y in points:
            dx=w-x if side else x
            y+=int(dx**1.35/30)-95
            if y<h:
                g.line((x,y,x,h),e)
                if rng.random()<.14:
                    z=rng.randint(22,147)
                    for j in range(1,9):
                        yy=y-z+j*z/9
                        r=z*j/48
                        g.polygon([(x-r,yy+12),(x,yy-z/3),(x+r,yy+12)],e)
    for _ in range(9):
        x,y=rng.randrange(x0-510,x0-180),rng.randrange(315,446)
        r=rng.randrange(6,19)
        g.line((x-r,y-r*.4,x,y,x+r,y-r*.6),e,3)
    noise=Image.effect_noise((w,h),12).convert('RGB')
    Image.blend(im,noise,.135).save('assets/images/landscape%d.jpg'%idx,quality=93)

"""Windows desktop launcher. All writes use the same checked core as the CLI."""
import time
import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
from queue import Queue, Empty
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter.font import Font

import patcher as core
import languages

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'
TITLE = 'Antigravity Lang'
VERSION = json.loads(core.DICT_PATH.read_text(encoding='utf-8'))['meta']['version']
WHITE, MUTED, BLUE = '#f6f8ff', '#b0afc6', '#b8adff'
GREEN, GOLD = '#67e5c2', '#ffce88'


LEGAL=json.loads((ROOT/'about.json').read_text(encoding='utf-8'))
TERMS_URL='https://antigravity.google/terms/'
DOWNLOAD_URL='https://antigravity.google/download/'
SUPPORT_URL='https://ko-fi.com/I4B52D1290'
PROJECT_URL='https://github.com/happy-games/antigravity-lang'


def about_pages(code='zh-CN'):
    pack=languages.read_pack(code)
    def tr(key):
        return pack.get(key,key)
    copy=LEGAL[code]
    license_text=(ROOT/'LICENSE').read_text(encoding='utf-8').strip()
    notices=(ROOT/'THIRD_PARTY_NOTICES.txt').read_text(encoding='utf-8').strip()
    credit=license_text.split('\n\n')[1] if code=='zh-CN' else '© 2026 AXZEN (@happy-games)\n'+PROJECT_URL
    return {
        tr('About'): [
            (tr('Unofficial language patch for Windows'),credit),
            (copy['support']+' · Ko-fi',SUPPORT_URL),
            (copy['terms'],copy['warning']+'\n'+TERMS_URL),
            ('Antigravity',copy['official']+'\n'+DOWNLOAD_URL),
            (tr('Original backup'),copy['backup']),
            ('F1    ·    '+tr('Quick guide'),'Ctrl + Alt + K    '+tr('Open language menu')+
             '\nCtrl + Alt + L    '+tr('Toggle English'))],
        copy['terms']: [
            ('Antigravity',copy['official']+'\n'+DOWNLOAD_URL),
            ('Antigravity    ·    § 6',copy['warning']+'\n'+TERMS_URL),
            (TITLE,copy['risk']),
            (TITLE+'    ·    LICENSE 1.0',copy['scope']),
            ('AXZEN    ·    @happy-games',copy['credit']+'\n'+PROJECT_URL),
            (tr('Third-party notices'),copy['limits'])],
        tr('License')+' · 中文': [tuple(part.partition('\n')[::2]) for part in license_text.split('\n\n')],
        tr('Third-party notices'): [('Python · Tcl/Tk · PyInstaller · OpenSSL', notices)]
    }


def dark_caption(window):
    if os.name == 'nt':
        window.update_idletasks()
        value = ctypes.c_int(1)
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), 4)
        value.value = 0x1c150d
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(value), 4)


def inspect(path):
    running = core.is_antigravity_running()
    if not path or not path.is_file():
        return running, None, None, '未找到客户端，请手动选择 app.asar 文件。'
    patched, targets = core.is_asar_patched(path)
    if not targets:
        return running, None, None, '未识别到兼容入口，请检查客户端版本和路径。'
    backup = Path(str(path) + core.BACKUP_SUFFIX)
    valid = False
    if backup.is_file():
        try:
            if patched:
                core._validate_original(backup, path, targets)
            elif core._digest(path) != core._digest(backup):
                return running, False, False, '备份与当前版本不同，汉化时将备份当前原版。'
            else:
                core._validate_original(backup, backup, targets)
            valid = True
        except Exception as exc:
            return running, patched, False, str(exc)
    if patched and not valid:
        return running, True, False, '缺少原版备份，请先找回同版本的 app.asar.bak。'
    return running, patched, valid, ''


def switch_client(path, menu=False):
    """Send the existing shortcut only to the matching foreground Electron window."""
    patched,targets=core.is_asar_patched(path) if path and path.is_file() else (False,[])
    if not patched:
        raise RuntimeError('请先选择客户端并安装语言补丁。')
    if menu:
        target=targets[0]
        runtime=target if target==core.PRELOAD else core.posixpath.join(core.posixpath.dirname(target),core.INJECT_FILENAME)
        if b'__ag_lang_menu__' not in core.read_file_from_asar(path,runtime):
            raise RuntimeError('当前补丁不支持语言菜单。请退出客户端后更新补丁。')
    exe = path.parent.parent / 'Antigravity.exe'
    if not exe.is_file():
        raise RuntimeError('找不到对应的 Antigravity.exe，请在客户端内按 Ctrl + Alt + L。')
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    kernel.OpenProcess.restype = wt.HANDLE
    user.GetForegroundWindow.restype = wt.HWND
    user.GetWindow.restype = wt.HWND
    callback = ctypes.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    windows = []

    def matches(hwnd):
        handle = wt.HWND(hwnd)
        name = ctypes.create_unicode_buffer(128)
        user.GetClassNameW(handle,name,len(name))
        if name.value != 'Chrome_WidgetWin_1' or not user.IsWindowVisible(handle) or user.GetWindow(handle,4):
            return False
        pid = wt.DWORD()
        user.GetWindowThreadProcessId(handle,ctypes.byref(pid))
        process = kernel.OpenProcess(0x1000,False,pid)
        if not process:
            return False
        try:
            buf = ctypes.create_unicode_buffer(32768)
            length = wt.DWORD(len(buf))
            return bool(kernel.QueryFullProcessImageNameW(wt.HANDLE(process),0,buf,ctypes.byref(length))
                        and Path(buf.value) == exe.absolute())
        finally:
            kernel.CloseHandle(wt.HANDLE(process))

    @callback
    def collect(hwnd,_):
        if matches(hwnd):
            windows.append(hwnd)
        return True

    user.EnumWindows(collect,0)
    if not windows:
        raise RuntimeError('请先打开 Antigravity 主窗口。')
    if len(windows)!=1:
        raise RuntimeError('检测到多个窗口，请在目标窗口按 Ctrl + Alt + L。')
    hwnd = windows[0]
    handle = wt.HWND(hwnd)
    if user.IsIconic(handle):
        user.ShowWindowAsync(handle,9)
    user.SetForegroundWindow(handle)
    import time
    for _ in range(15):
        time.sleep(0.04)
        if user.GetForegroundWindow()==hwnd and not user.IsIconic(handle):
            break
    else:
        raise RuntimeError('无法激活客户端，请在 Antigravity 内按 Ctrl + Alt + L。')

    class Keyboard(ctypes.Structure):
        _fields_ = [('vk',wt.WORD),('scan',wt.WORD),('flags',wt.DWORD),
                    ('time',wt.DWORD),('extra',ctypes.c_size_t)]

    class Input(ctypes.Structure):
        # Win64 INPUT has an 8-byte aligned union sized for MOUSEINPUT.
        _fields_ = [('kind',wt.DWORD),('key',Keyboard),('padding',ctypes.c_byte*8)]

    keys = (0x11,0x12,0x4B if menu else 0x4C)
    events = (Input*6)(*([Input(1,Keyboard(k,0,0)) for k in keys] +
                         [Input(1,Keyboard(k,0,2)) for k in reversed(keys)]))
    if any(user.GetAsyncKeyState(k)&0x8000 for k in (*keys,0x10,0x5B,0x5C)):
        raise RuntimeError('请松开键盘上的组合键，再点击切换。')
    if not matches(hwnd) or user.GetForegroundWindow()!=hwnd or not user.IsWindowEnabled(handle):
        raise RuntimeError('客户端窗口已变化，未发送快捷键。')
    if user.SendInput(len(events),events,ctypes.sizeof(Input))!=len(events):
        raise RuntimeError('快捷键发送失败，请在客户端内按 Ctrl + Alt + L。')


class Window:
    def __init__(self, root):
        self.root = root
        root.title(TITLE)
        root.iconbitmap(str(ASSETS/'app.ico'))
        root.configure(bg='#101019')
        root.resizable(False, False)
        root.protocol('WM_DELETE_WINDOW', self.close)
        dpi = root.winfo_fpixels('1i') / 96
        limit = min((root.winfo_screenwidth()-24)/700,(root.winfo_screenheight()-100)/568)
        choices = [int(p.stem[5:]) for p in ASSETS.glob('panel*.png')]
        pct = min(choices,key=lambda n: abs(n-100*min(dpi,limit)))
        self.s = pct/100
        self.bg = tk.PhotoImage(file=str(ASSETS/f'panel{pct}.png'))
        self.rtl_bg = None
        w,h = self.bg.width(), self.bg.height()
        root.geometry(f'{w}x{h}+{max(0,(root.winfo_screenwidth()-w)//2)}+{max(0,(root.winfo_screenheight()-h)//2-26)}')
        dark_caption(root)
        self.c = tk.Canvas(root,width=w,height=h,highlightthickness=0,bg='#101019')
        self.c.pack()
        self.fonts = {}
        self.controls = {}
        self.guide = None
        root.bind('<F1>',lambda e:self.show_guide(int(bool(self.patched))))
        root.bind('<Escape>',lambda e:self.show_guide(None) if self.guide is not None else None)
        self.queue = Queue()
        self.busy = False
        self.running = None
        self.patched = self.valid = None
        self.system_language = languages.detect()
        self.language = languages.preferred(self.system_language)
        self.coverage = languages.coverage()
        self.pack = languages.read_pack(self.language)
        self.path = None
        self.client_version = ''
        self.note = self.issue = ''
        self.tone = MUTED
        self.focus = None
        root.bind('<F5>',lambda e:self.run() if self.guide is None else None)
        root.bind('<Control-o>',lambda e:self.choose() if self.guide is None else None)
        root.bind('<Tab>',lambda e:self.tab(-1 if e.state & 1 else 1))
        root.bind('<Return>',self.activate)
        root.bind('<space>',self.activate)
        self.c.bind('<Motion>',self.motion)
        self.logo_animating=False
        self.c.bind('<Leave>',lambda e:self.hover(None))
        self.c.bind('<ButtonRelease-1>',self.click)
        self.hot = None
        self.cup=tk.PhotoImage(file=str(ASSETS/f'cup{pct}.png'))
        self.badge=tk.PhotoImage(file=str(ASSETS/f'badge{pct}.png'))
        self.intro = None
        enabled = wt.BOOL()
        if os.name=='nt' and ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(enabled),0) and enabled.value:
            self.motion_ok=True
            self.start_intro(w,h)
        self.run()

    def start_intro(self,w,h):
        self.frames=tk.PhotoImage(file=str(ASSETS/'flight.png'))
        self.intro=tk.Canvas(self.root,highlightthickness=0,bg='#101019',width=w,height=h)
        self.intro.place(x=0,y=0)
        self.intro.create_text(w/2,h/2+self.px(76),text=TITLE,font=self.font(25,True,'Segoe UI'),fill=WHITE)
        self.tile=tk.PhotoImage(width=192,height=192)
        self.symbol=self.intro.create_image(w/2,h/2-self.px(20))
        self.intro.bind('<ButtonRelease-1>',self.end_intro)
        self.skip_binding=self.root.bind('<KeyPress>',self.end_intro,add='+')
        self.started=time.monotonic()
        self.animate()

    def animate(self):
        if self.intro is None:
            return
        frame=int((time.monotonic()-self.started)*32)
        if frame>=36:
            self.end_intro()
            return
        self.tile.tk.call(self.tile,'copy',self.frames,'-from',frame*192,0,(frame+1)*192,192,
                          '-compositingrule','set')
        size=self.px(108)
        self.sprite=self.tile.zoom(2).subsample(max(2,round(384/size)))
        self.intro.itemconfigure(self.symbol,image=self.sprite)
        self.root.after(24,self.animate)

    def end_intro(self,event=None):
        if self.intro is not None:
            self.root.unbind('<KeyPress>',self.skip_binding)
            self.intro.destroy()
            self.intro=self.frames=self.tile=self.sprite=None
        return 'break'

    def px(self,v):
        return round(v*self.s)

    @property
    def rtl(self):
        return self.language=='ar'

    def logical_x(self,x,w=0):
        return 700-x-w if self.rtl else x

    def font(self,size,bold=False,family='Microsoft YaHei UI'):
        if self.rtl and family=='Microsoft YaHei UI':
            family='Segoe UI'
        key = size,bold,family
        if key not in self.fonts:
            self.fonts[key] = Font(family=family,size=-self.px(size),weight='bold' if bold else 'normal')
        return self.fonts[key]

    def text(self,x,y,value,size=14,color=WHITE,bold=False,anchor='w',family='Microsoft YaHei UI',width=0):
        if self.rtl:
            anchor={'w':'e','e':'w'}.get(anchor,anchor)
        self.c.create_text(self.px(self.logical_x(x)),self.px(y),text=value,fill=color,anchor=anchor,
                           justify='right' if self.rtl else 'left',
                           font=self.font(size,bold,family),width=self.px(width))

    def box(self,x,y,w,h,r,fill,edge):
        x=self.logical_x(x,w)
        x2,y2=x+w,y+h
        pts=(x+r,y,x2-r,y,x2,y,x2,y+r,x2,y2-r,x2,y2,x2-r,y2,
             x+r,y2,x,y2,x,y2-r,x,y+r,x,y)
        self.c.create_polygon(*map(self.px,pts),smooth=True,splinesteps=20,
                              fill=fill,outline=edge,width=max(1,self.px(1)))

    def glyph(self,name,x,y,size,color):
        # A shared 24-unit grid keeps symbols consistent without relying on system fonts.
        x=self.logical_x(x)
        def pt(a,b):
            return self.px(x+(a-12)*size/24),self.px(y+(b-12)*size/24)
        weight=max(1,self.px(size*.082))
        def line(*ps):
            self.c.create_line(*(pt(a,b) for a,b in ps),fill=color,width=weight,capstyle='round',joinstyle='round')
        def oval(a,b,c,d):
            self.c.create_oval(*pt(a,b),*pt(c,d),outline=color,width=weight)
        if name=='book':
            line((12,6),(7,4),(2,4),(2,18),(7,18),(12,20),(17,18),(22,18),(22,4),(17,4),(12,6),(12,20))
        elif name=='globe':
            oval(2,2,22,22);oval(8,2,16,22);line((2,12),(22,12))
        elif name=='layers':
            line((2,7),(12,2),(22,7),(12,12),(2,7))
            for h in (12,17):line((2,h),(12,h+5),(22,h))
        elif name=='display':
            line((3,4),(21,4),(21,17),(3,17),(3,4));line((12,17),(12,21));line((8,21),(16,21))
        elif name=='shield':
            line((12,2),(21,5),(20,15),(17,19),(12,22),(7,19),(4,15),(3,5),(12,2))
            line((8,12),(11,15),(16,9))
        elif name=='folder':
            line((2,5),(9,5),(11,8),(22,8),(22,20),(2,20),(2,5))
        elif name=='file':
            line((5,2),(14,2),(19,7),(19,22),(5,22),(5,2));line((14,2),(14,8),(19,8))
        elif name=='info':
            oval(2,2,22,22);line((12,11),(12,17));line((12,7),(12,7.5))
        elif name=='download':
            line((12,2),(12,15));line((7,10),(12,15),(17,10));line((3,16),(3,21),(21,21),(21,16))
        elif name=='undo':
            line((8,4),(3,9),(8,14));line((3,9),(15,9),(19,11),(21,15),(21,19))
        elif name=='switch':
            line((3,7),(21,7),(17,3));line((21,17),(3,17),(7,21))
        elif name=='refresh':
            self.c.create_arc(*pt(3,3),*pt(21,21),start=40,extent=285,style='arc',outline=color,width=weight)
            line((20,1),(20,7),(14,7))

    def button(self,key,x,y,w,h,label,action,icon='',enabled=True,primary=False,flat=False):
        active=enabled and not self.busy
        over=active and self.hot==key
        if primary:
            bg=('#886bff' if over else '#7257ed') if active else '#332e53'
            fg=WHITE if active else '#a49ccc'
            edge=bg
        else:
            bg='#34334b' if over else '#232332'
            fg=WHITE if active else '#8997b7'
            edge='#8176ce' if over else '#38384b'
        if key=='refresh' and not flat:
            bg='#464168' if over else '#332f54'
            edge='#575180'
        if flat and not over:
            bg=edge=''
            fg=GREEN if active and key=='refresh' else MUTED
        if active:
            self.controls[key]=(self.logical_x(x,w),y,w,h,action)
            if self.focus==key:
                edge='#d3fff7'
        if key=='support':
            bg,edge,fg=('#563236' if over else '#31232b'),('#fc8866' if over or self.focus==key else '#57343c'),WHITE
        self.box(x,y,w,h,16 if h>40 else 13,bg,edge)
        big=h>40
        size=14 if big else 13
        while size>10 and self.font(size,big).measure(label)>self.px(w-(36 if icon else 10)):
            size-=1
        cx,cy=x+w/2,y+h/2
        if icon:
            offset=self.font(size,big).measure(label)/self.s/2
            if icon=='cup':
                if hasattr(self,'cup'):
                    self.c.create_image(self.px(self.logical_x(cx-offset-6)),self.px(cy),image=self.cup)
            else:
                self.glyph(icon,cx-offset-6,cy,18 if big else 16,fg)
            cx+=13
        self.text(cx,cy,label,size,fg,big,'center')

    def t(self, key):
        return self.pack.get(key,key)

    def explain(self,error):
        if error=='multiple':
            return self.t('Multiple installations found. Select the Antigravity.exe you want to use.')
        if error=='invalid':
            return self.t('No compatible Antigravity found. Select the installation folder or file.')
        if self.language=='zh-CN':
            return str(error)
        text=str(error)
        if '主窗口' in text:
            return self.t('Open the main window of Antigravity first.')
        if '更新补丁' in text or '安装语言补丁' in text:
            return self.t('Update the patch first.')
        if '正在运行' in text or '请先完全退出' in text:
            return self.t('Close Antigravity before installing or restoring.')
        if '未找到客户端' in text or '找不到文件' in text or '未识别' in text:
            return self.t('Select the application file.')+' · app.asar'
        if '备份' in text or '原版文件' in text:
            return self.t('Invalid backup')+' · app.asar.bak'
        return self.t('Operation failed. Check the files and try again.')

    def popup(self,title,subtitle,height):
        p=self.px
        dlg=tk.Toplevel(self.root,bg='#101019')
        dlg.title(TITLE+' · '+title)
        dlg.transient(self.root)
        dlg.iconbitmap(str(ASSETS/'app.ico'))
        w,h=p(648),p(height)
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w)//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-h)//2
        dlg.geometry(f'{w}x{h}+{max(0,x)}+{max(0,y)}')
        dlg.resizable(False,False)
        dark_caption(dlg)
        banner=tk.PhotoImage(master=dlg)
        banner.tk.call(str(banner),'copy',str(self.bg),'-from',p(26),p(105),p(26)+w,p(105)+p(106))
        head=tk.Canvas(dlg,bg='#201e39',height=p(106),highlightthickness=0)
        head.pack(fill='x')
        head.art=banner.subsample(-1,1) if self.rtl else banner
        head.create_image(0,0,image=head.art,anchor='nw')
        for value,y,size,bold,color in [(title,37,23,True,WHITE),(subtitle,73,13,False,'#d0caff')]:
            while size>11 and self.font(size,bold).measure(value)>p(397):
                size-=1
            head.create_text(p(624 if self.rtl else 24),p(y),text=value,fill=color,
                             anchor='e' if self.rtl else 'w',font=self.font(size,bold),width=p(400),
                             justify='right' if self.rtl else 'left')
        dlg.bind('<Escape>',lambda e:dlg.destroy())
        dlg.grab_set()
        return dlg

    def reader(self,dlg):
        from tkinter import ttk
        p=self.px
        panel='#191925'
        frame=tk.Frame(dlg,bg=panel,highlightthickness=1,highlightbackground='#313146')
        frame.pack(fill='both',expand=True,padx=p(20),pady=(0,p(16)))
        style=ttk.Style(dlg)
        if style.theme_use()!='clam':
            style.theme_use('clam')
        style.configure('Lang.Vertical.TScrollbar',background='#45435e',troughcolor=panel,
                        bordercolor=panel,lightcolor=panel,darkcolor=panel,arrowcolor=BLUE,
                        arrowsize=p(12))
        style.map('Lang.Vertical.TScrollbar',background=[('active','#706799')])
        box=tk.Text(frame,bg=panel,fg='#deddec',wrap='word',font=self.font(13),spacing2=p(3),
                    spacing3=p(6),padx=p(16),pady=p(12),bd=0,highlightthickness=0,
                    selectbackground='#514780',selectforeground=WHITE)
        bar=ttk.Scrollbar(frame,style='Lang.Vertical.TScrollbar',command=box.yview)
        def scroll(first,last):
            bar.set(first,last)
            if float(first)<=0 and float(last)>=1:
                bar.pack_forget()
            elif not bar.winfo_manager():
                bar.pack(before=box,side='left' if self.rtl else 'right',fill='y')
        box.configure(yscrollcommand=scroll)
        box.pack(expand=True,fill='both')
        box.tag_configure('heading',foreground=BLUE,font=self.font(15,True),spacing1=p(5))
        box.tag_configure('rtl',justify='right')
        box.tag_configure('risk',foreground=MUTED)
        box.tag_configure('warning',foreground=GOLD,background='#332932',spacing1=p(6))
        box.tag_configure('link',foreground=BLUE,font=self.font(12))
        box.tag_configure('path',foreground='#bcd1ec',font=self.font(12,False,'Consolas'),wrap='char')
        for url in (PROJECT_URL,TERMS_URL,DOWNLOAD_URL):
            tag='url:'+url
            def launch(event,target=url):
                try:
                    os.startfile(target)
                except OSError:
                    messagebox.showinfo(TITLE,target,parent=dlg)
            box.tag_configure(tag,foreground=BLUE,underline=True)
            box.tag_bind(tag,'<Button-1>',launch)
            box.tag_bind(tag,'<Enter>',lambda e:box.configure(cursor='hand2'))
            box.tag_bind(tag,'<Leave>',lambda e:box.configure(cursor='xterm'))
        return box

    def choose_language(self):
        p=self.px
        dlg=self.popup(self.t('Assistant & install language'),
                       '★  '+self.t('Recommended')+'   ·   '+languages.NAMES[self.system_language],526)
        grid=tk.Frame(dlg,bg='#101019')
        grid.pack(padx=p(16),pady=(p(13),p(6)),fill='both',expand=True)
        cards=[]
        common=len({self.coverage[k] for k in languages.NAMES if k!='en'})==1
        summary=self.t('Fixed UI strings')
        if common:
            summary+='    ·    '+self.coverage['zh-CN']
        tk.Label(dlg,text=summary,bg='#101019',fg=MUTED,font=self.font(12)).pack(pady=(0,p(12)))
        def choose(code):
            self.pack=languages.read_pack(code)
            self.language=code
            dlg.destroy()
            self.note=self.issue_text() if self.patched is None else ''
            self.tone=MUTED
            try:
                languages.remember(code)
            except OSError:
                self.note,self.tone=self.t('Could not save language.'),GOLD
            self.hot=self.focus=None
            self.redraw()
        def card(i,code,label):
            selected=code==self.language
            tile=tk.Canvas(grid,width=1,height=1,highlightthickness=0,bg='#101019',
                           cursor='hand2',takefocus=True)
            cards.append(tile)
            tile.grid(row=i//4,column=3-i%4 if self.rtl else i%4,sticky='nsew',padx=p(4),pady=p(4))
            grid.columnconfigure(i%4,weight=1,uniform='col')
            grid.rowconfigure(i//4,weight=1,uniform='row')
            def paint(event=None):
                w,h=tile.winfo_width(),tile.winfo_height()
                hover=tile.focus_get()==tile or tile.winfo_containing(*tile.winfo_pointerxy())==tile
                tile.delete('all')
                r=p(12)
                tile.create_polygon(1,r,1,1,r,1,w-r,1,w-1,1,w-1,r,w-1,h-r,w-1,h-1,w-r,h-1,
                                    r,h-1,1,h-1,1,h-r,smooth=True,
                                    fill='#382e6b' if selected else '#29283f' if hover else '#1b1b29',
                                    outline=BLUE if hover else '#896dff' if selected else '#333248',width=p(1))
                size=14
                while size>10 and self.font(size,True).measure(label)>w-p(14):
                    size-=1
                tile.create_text(w/2,h/2-p(10),text=label,font=self.font(size,True),fill=WHITE)
                detail=code.upper() if common else self.coverage[code]
                if code==self.system_language:
                    detail='★  '+detail
                if selected:
                    detail+='   ✓'
                tile.create_text(w/2,h/2+p(12),text=detail,font=self.font(11,selected),
                                 fill=GREEN if selected or code==self.system_language else MUTED)
            for event in ('<Configure>','<Enter>','<Leave>','<FocusIn>','<FocusOut>'):
                tile.bind(event,paint)
            for event in ('<Button-1>','<Return>','<space>'):
                tile.bind(event,lambda e:choose(code))
            direction=-1 if self.rtl else 1
            for key,delta in [('Left',-direction),('Right',direction),('Up',-4),('Down',4)]:
                tile.bind('<'+key+'>',lambda e,d=delta:cards[(i+d)%len(cards)].focus_set())
            if selected:
                tile.focus_set()
        for i,(code,label) in enumerate(languages.NAMES.items()):
            card(i,code,label)

    def show_guide(self,topic):
        if self.busy:
            return
        self.guide=topic
        self.hot=self.focus=None
        self.redraw()

    def draw_guide(self):
        topics=[self.t('Apply patch'),self.t('Open language menu'),LEGAL[self.language]['restore']]
        exit_tip=self.t('Close Antigravity before installing or restoring.')
        steps=[
            [(self.t('Client location'),self.t('Select Antigravity.exe only if the app was not detected.')),
             (self.t('Refresh'),exit_tip),
             (topics[0],self.t('Choose a language below, click install and check the path.'))],
            [(self.t('Client status'),self.t('Open Antigravity, then refresh to switch languages here.') if self.patched else self.t('Install once, then switch languages in Antigravity without restarting.')),
             (topics[1]+'    ·    Ctrl + Alt + K',self.t('Choose a language in Antigravity. Changes take effect immediately.')),
             (self.t('Toggle English'),self.t('For temporary English, press Ctrl + Alt + L without uninstalling.'))],
            [(self.t('Refresh'),exit_tip),
             (self.t('Original backup'),'app.asar.bak    ·    '+(self.t('Verified') if self.valid else self.t('Invalid backup') if self.patched else self.t('Pending'))),
             (topics[2],self.t('Only after backup verification, click restore, check the path and confirm.'))]
        ]
        self.fit(49,147,self.t('What would you like to do?'),604,20,WHITE,True)
        for i,label in enumerate(topics):
            self.button('topic'+str(i),48+i*205,180,194,40,label,
                        lambda i=i:self.show_guide(i),primary=i==self.guide)
        recommended=int(bool(self.patched))
        self.fit(49,246,self.t('Recommended')+'   ·   '+topics[recommended],600,13,GREEN)
        for i,(title,detail) in enumerate(steps[self.guide]):
            y=320+i*70
            self.box(49,y-16,32,32,16,'#332e53','#332e53')
            self.text(65,y,str(i+1),14,GREEN,True,'center')
            self.fit(96,y-10,title,551,14,WHITE,True)
            self.fit(96,y+15,detail,550,13,MUTED)
        self.button('home',368,510,286,44,self.t('Back to home'),lambda:self.show_guide(None),primary=True)
        self.text(49,532,'Esc   ·   '+self.t('Back to home'),12,MUTED)

    def redraw(self):
        if getattr(self,'intro',None) is not None and self.guide is not None:
            self.end_intro()
        self.controls.clear()
        self.c.delete('all')
        if self.rtl and self.rtl_bg is None:
            self.rtl_bg=self.bg.subsample(-1,1)
        self.c.create_image(0,0,image=self.rtl_bg if self.rtl else self.bg,anchor='nw')
        if hasattr(self,'badge'):
            self.c.create_image(self.px(self.logical_x(46)),self.px(39),image=self.badge)
        self.text(77,38,TITLE,21,WHITE,True,'w','Segoe UI')
        self.box(258,27,62,24,10,'#232236','#302e48')
        self.text(289,39,'v'+VERSION,12,BLUE,True,'center','Segoe UI')
        if self.guide is not None:
            self.box(24,78,652,422,20,'#191925','#303041')
            self.draw_guide()
            return
        self.button('guide',341,21,157,36,self.t('Quick guide')+'   F1',
                    lambda:self.show_guide(int(bool(self.patched))),'book',flat=True)
        self.button('language',508,20,166,38,languages.NAMES[self.language]+'   ▾',self.choose_language,'globe')
        known=self.patched is not None
        live=known and self.patched and self.running
        ready=known and self.running is False
        blocked=self.patched and not self.valid
        status=self.t('Pending') if self.running is None else self.t('Running') if self.running else self.t('Closed')
        title=self.t('Client language') if known else self.t('Client location')
        hint=self.t('Select Antigravity.exe or resources/app.asar.')
        if live:
            hint=self.t('Choose a language in Antigravity. Changes take effect immediately.')
        elif known:
            if self.patched:
                hint=self.t('Open Antigravity, then refresh to switch languages here.')
            else:
                hint=self.t('Install once, then switch languages in Antigravity without restarting.')
        self.fit(50,119,title,360,24,WHITE,True)
        self.fit(50,164,self.note or hint,353,13,self.tone if self.note else '#cfcee5')
        if live:
            self.button('menu',50,202,192,41,self.t('Open language menu'),lambda:self.run('menu'),'globe',primary=True)
            self.button('switch',251,202,188,41,self.t('Toggle English'),self.switch,'switch')
            for x,key in [(146,'K'),(345,'L')]:
                self.text(x,255,'Ctrl + Alt + '+key,11,MUTED,False,'center','Segoe UI')
        elif not known:
            self.button('folder',50,203,175,41,self.t('Choose folder'),lambda:self.choose(True),'folder',primary=True)
            self.button('pick',235,203,166,41,self.t('Choose file'),self.choose,'file')
        elif ready and not self.patched:
            self.button('patch',50,203,314,41,self.t('Apply patch')+'   ·   '+languages.NAMES[self.language],
                        lambda:self.confirm('patch'),'download',primary=True)
        else:
            self.button('refresh',50,203,164,39,self.t('Refresh'),self.run,'refresh')
            self.text(232,223,'F5',12,MUTED,False,'w','Segoe UI')
        self.fit(48,318,self.t('Patch management'),363,18,WHITE,True)
        if live or not known or (ready and not self.patched):
            self.button('refresh',490,302,165,32,self.t('Refresh'),self.run,'refresh',flat=True)
        else:
            self.fit(650,318,'Antigravity  '+self.client_version,214,13,MUTED,False,'e')
        values=[status,self.t('Pending') if not known else self.t('Installed patch') if self.patched else self.t('Not patched'),
                self.t('Verified') if self.valid else self.t('Invalid backup') if blocked else self.t('Pending')]
        for i,(label,symbol) in enumerate([(self.t('Client status'),'display'),(self.t('Patch status'),'layers'),(self.t('Original backup'),'shield')]):
            x=48+i*206
            color=[GREEN if self.running else BLUE,BLUE,GREEN if self.valid else GOLD if blocked else MUTED][i]
            self.box(x,353,38,38,12,'#20353a' if color==GREEN else '#2b2948','')
            self.glyph(symbol,x+19,372,20,color)
            self.fit(x+49,359,label,136,12,MUTED)
            self.fit(x+49,382,values[i],136,14,GOLD if i==2 and blocked else WHITE,True)
        path=str(self.path) if self.path else '—'
        base=os.environ.get('LOCALAPPDATA','')
        if base and path.lower().startswith(base.lower()+os.sep):
            path='%LOCALAPPDATA%'+path[len(base):]
        while len(path)>1 and self.font(12,False,'Segoe UI').measure(path)>self.px(426):
            path='…'+path[2:]
        self.glyph('folder',57,444,18,MUTED)
        self.text(76,444,path,12,MUTED,False,'w','Segoe UI')
        if known:
            self.button('pick',511,427,143,34,self.t('Choose file'),self.choose,'file')
        if self.hot=='language' or self.focus=='language':
            self.box(364,64,310,36,10,'#29263e','#585271')
            self.fit(519,82,self.t('Assistant & install language'),293,12,WHITE,False,'center')
        about=self.t('About')+'  ·  '+LEGAL[self.language]['terms']
        if self.font(12).measure(about)>self.px(160):
            about=self.t('About')
        self.button('info',17,507,92,38,self.t('About'),self.info,'info',flat=True)
        self.button('support',115,507,104,38,'Ko-fi',self.support,'cup')
        if self.hot in ('support','info') or self.focus in ('support','info'):
            support=(self.hot or self.focus)=='support'
            tip=LEGAL[self.language]['support']+'  ·  '+SUPPORT_URL if support else about
            self.box(24,456,352,38,10,'#29263e','#585271')
            self.fit(200,475,tip,330,12,WHITE,False,'center')
        if self.patched:
            tip=self.t('Exit Antigravity, then refresh to update or restore.') if self.running else ''
            if blocked:
                tip=self.explain(self.issue or '缺少备份')
            if tip:
                self.fit(350,493,tip,640,12,GOLD if blocked else MUTED,False,'center')
            self.button('restore',238,505,220,43,LEGAL[self.language]['restore'],lambda:self.confirm('restore'),
                        'undo',ready and self.valid)
            self.button('patch',471,505,204,43,self.t('Update patch'),lambda:self.confirm('patch'),
                        'download',ready and self.valid,primary=True)
        else:
            tip=self.t('Close Antigravity before installing or restoring.') if self.running else self.t('Ready to install. Original files will be backed up.') if known else self.t('Assistant & install language')+'  ·  '+languages.NAMES[self.language]
            self.fit(670,525,tip,448,12,MUTED,False,'e')

    def fit(self,x,y,value,width,size,color,bold=False,anchor='w'):
        while size>11 and self.font(size,bold).measure(value)>self.px(width):
            size-=1
        self.text(x,y,value,size,color,bold,anchor,width=width)

    def issue_text(self):
        return self.explain(self.issue) if self.issue else ''

    def hit(self,event):
        for key,(x,y,w,h,_) in self.controls.items():
            if x<=event.x/self.s<=x+w and y<=event.y/self.s<=y+h:
                return key

    def hover(self,key):
        if self.hot!=key:
            self.hot=key
            self.c.configure(cursor='hand2' if key else '')
            self.redraw()

    def motion(self,event):
        self.hover(self.hit(event))
        inside=abs(event.x-self.px(self.logical_x(46)))<self.px(25) and abs(event.y-self.px(39))<self.px(25)
        if inside and not getattr(self,'inside_logo',False) and not self.logo_animating and getattr(self,'motion_ok',False):
            self.logo_animating=True
            self.shine(0)
        self.inside_logo=inside

    def shine(self,frame):
        self.c.delete('spark')
        if frame>=19:
            self.logo_animating=False
            return
        # A single glint follows the wing on pointer entry.
        t=frame/19
        x=self.logical_x(46)-8+29*t
        y=39+6-13*t
        r=5*(4*t*(1-t))
        coords=(x,y-r,x+r/4,y-r/4,x+r,y,x+r/4,y+r/4,x,y+r,x-r/4,y+r/4,x-r,y,x-r/4,y-r/4)
        self.c.create_polygon(*map(self.px,coords),fill='white',tags='spark')
        self.root.after(22,lambda:self.shine(frame+1))

    def click(self,event):
        key=self.hit(event)
        if key:
            self.focus=None
            self.controls[key][-1]()

    def tab(self,step):
        keys=list(self.controls)
        if keys:
            idx=keys.index(self.focus) if self.focus in keys else (-1 if step>0 else 0)
            self.focus=keys[(idx+step)%len(keys)]
            self.redraw()
        return 'break'

    def activate(self,event):
        if self.focus in self.controls:
            self.controls[self.focus][-1]()

    def alert(self,detail,warning=False):
        if self.rtl and os.name=='nt':
            ctypes.windll.user32.MessageBoxW(self.root.winfo_id(),detail,TITLE,
                                             0x180000 | (0x30 if warning else 0x10))
        else:
            show=messagebox.showwarning if warning else messagebox.showerror
            show(TITLE,detail,parent=self.root)

    def choose(self,folder=False):
        if self.busy:
            return
        initial=str(self.path.parent) if self.path else None
        if folder:
            selection=filedialog.askdirectory(parent=self.root,title=self.t('Choose folder'),
                                               initialdir=initial,mustexist=True)
        else:
            selection=filedialog.askopenfilename(parent=self.root,title=self.t('Choose file'),
                initialdir=initial,filetypes=[('Antigravity','app.asar Antigravity.exe'),(self.t('All files'),'*.*')])
        if selection:
            self.run('scan',selection)

    def switch(self):
        if not self.busy:
            self.run('switch')

    def confirm(self,action):
        if not self.path or self.busy:
            return
        prompt=self.t('Restore the original files from the backup?') if action=='restore' else self.t('Back up the original files and install the language patch?')
        copy=LEGAL[self.language]
        label=copy['restore'] if action=='restore' else self.t('Update patch') if self.patched else self.t('Apply patch')
        p=self.px
        dlg=self.popup(label,TITLE+'    /    '+languages.NAMES[self.language]+
                       ('    ·    Ctrl + Alt + K' if action=='patch' else ''),558 if action=='patch' else 440)
        align='right' if self.rtl else 'left'
        end='left' if self.rtl else 'right'
        tk.Label(dlg,text=prompt,bg='#101019',fg=WHITE,font=self.font(15,True),
                 wraplength=p(602),anchor='e' if self.rtl else 'w',justify=align).pack(fill='x',padx=p(22),pady=p(12))
        footer=tk.Frame(dlg,bg='#101019')
        footer.pack(side='bottom',fill='x',padx=p(20),pady=(0,p(17)))
        authorized=tk.BooleanVar(master=dlg,value=False)
        def toggle():
            enabled=authorized.get()
            proceed.configure(state='normal' if enabled else 'disabled',bg='#7054e8' if enabled else '#28273b')
        if action=='patch':
            tk.Checkbutton(dlg,text=copy['ack'],variable=authorized,command=toggle,anchor='e' if self.rtl else 'w',
                wraplength=p(560),font=self.font(13,True),justify=align,cursor='hand2',
                bg='#101019',fg=WHITE,activebackground='#101019',activeforeground=BLUE,
                selectcolor='#5741c5').pack(side='bottom',fill='x',padx=p(21),pady=(0,p(12)))
        box=self.reader(dlg)
        box.insert('end',str(self.path)+'\n','path')
        if action=='patch':
            box.insert('end',copy['official']+'\n')
            box.insert('end',DOWNLOAD_URL+'\n',('link','url:'+DOWNLOAD_URL))
            box.insert('end',copy['warning']+'\n','warning')
            box.insert('end',TERMS_URL+'\n',('link','url:'+TERMS_URL))
        box.insert('end',copy['risk'],'risk')
        if self.rtl:
            box.tag_add('rtl','1.0','end')
        box.configure(state='disabled')
        def approve():
            if action=='patch' and not authorized.get():
                return
            dlg.destroy()
            self.run(action)
        def option(text,callback,color,width):
            button=tk.Button(footer,text=text,command=callback,relief='flat',bg=color,fg=WHITE,
                             disabledforeground='#9591ab',cursor='hand2',activebackground='#493b85',
                             activeforeground=WHITE,bd=0,wraplength=p(width),pady=p(9),font=self.font(14,True))
            button.bind('<Return>',lambda e:button.invoke())
            return button
        cancel=option(copy['cancel'],dlg.destroy,'#252536',180)
        proceed=option(label,approve,'#7054e8',368)
        cancel.pack(side='right' if self.rtl else 'left',ipadx=p(28),fill='y')
        tk.Frame(footer,width=p(10),bg='#101019').pack(side=('right' if self.rtl else 'left'))
        proceed.pack(side=end,fill='both',expand=True)
        if action=='patch':
            toggle()
        cancel.focus_set()

    def run(self,action='scan',selection=None):
        if self.busy:
            return
        self.busy=True
        self.focus=self.hot=None
        self.c.configure(cursor='watch')
        self.note={'scan':self.t('Checking files…'),'switch':self.t('Switching…'),'menu':self.t('Switching…'),
                   'patch':self.t('Installing…'),'restore':self.t('Restoring…')}[action]
        self.tone=BLUE
        self.redraw()
        path=self.path
        previous=self.client_version
        def worker():
            nonlocal path
            try:
                if action=='scan':
                    if selection:
                        path=core.resolve_asar_path(selection)
                    elif not path or not path.exists():
                        found=core.find_antigravity_asars()
                        if len(found)>1:
                            self.queue.put((None,(None,None,None,'multiple'),None,''))
                            return
                        path=found[0] if found else None
                version=core.installation_version(path) if path else ''
                if not version or (action!='scan' and version!=previous):
                    self.queue.put((None,(None,None,None,'invalid'),None,''))
                    return
                if action in ('switch','menu'):
                    switch_client(path,menu=action=='menu')
                elif action=='patch':
                    core.patch_asar(path,language=self.language)
                elif action=='restore':
                    core.restore_asar(path)
                state=inspect(path)
                if action in ('patch','restore') and (state[1] != (action=='patch') or not state[2]):
                    raise RuntimeError(state[3] or '操作后校验未通过，请检查文件。')
                self.queue.put((path,state,None,version))
            except Exception as exc:
                self.queue.put((path,None,str(exc),previous))
        Thread(target=worker,daemon=True).start()
        self.root.after(70,lambda:self.poll(action))

    def poll(self,action):
        try:
            self.path,state,error,self.client_version=self.queue.get_nowait()
        except Empty:
            self.root.after(70,lambda:self.poll(action))
            return
        self.busy=False
        self.c.configure(cursor='')
        if action in ('switch','menu') and error:
            shortcut='Ctrl + Alt + K' if action=='menu' else 'Ctrl + Alt + L'
            detail=self.explain(error).replace('Ctrl + Alt + L',shortcut)
            self.note,self.tone=detail if shortcut in detail else detail+' · '+shortcut,GOLD
            self.redraw()
            return
        if state:
            self.running,self.patched,self.valid,self.issue=state
            issue=self.issue
            if issue and self.patched is None:
                self.note,self.tone=self.explain(issue),GOLD
            elif action in ('switch','menu'):
                self.note,self.tone=self.t('Shortcut sent. Check the application window.'),GREEN
            elif action=='restore':
                self.note,self.tone=self.t('Restored and verified.'),GREEN
            elif action=='patch':
                self.note,self.tone=self.t('Installed. Restart Antigravity.'),GREEN
            else:
                self.note,self.tone='',MUTED
        else:
            self.issue=error
            self.running=self.patched=self.valid=None
            self.note,self.tone=self.t('Operation failed. Check the files and try again.'),GOLD
        self.redraw()
        if error:
            self.alert(self.explain(error))

    def support(self):
        try:
            os.startfile(SUPPORT_URL)
        except OSError:
            messagebox.showinfo('Ko-fi',SUPPORT_URL,parent=self.root)

    def info(self):
        pages=about_pages(self.language)
        dlg=self.popup(self.t('About')+'    /    '+TITLE,
                       'v'+VERSION+'    ·    Windows    ·    '+languages.NAMES[self.language],554)
        bg,panel='#101019','#191925'
        start,end=('right','left') if self.rtl else ('left','right')
        tabs=tk.Frame(dlg,bg=bg)
        tabs.pack(fill='x',padx=self.px(20),pady=self.px(12))
        box=self.reader(dlg)
        qr=tk.PhotoImage(file=str(ASSETS/'kofi-qr.png')).subsample(max(2,round(820/self.px(110))))
        buttons={}
        def select(page):
            for name,button in buttons.items():
                button.configure(bg='#393064' if name==page else bg,fg=WHITE if name==page else MUTED)
            box.configure(state='normal')
            box.delete('1.0','end')
            for heading,body in pages[page]:
                if heading and body!=SUPPORT_URL:
                    box.insert('end',heading+'\n','heading')
                if body==SUPPORT_URL:
                    row=tk.Frame(box,bg='#252231',padx=self.px(10),pady=self.px(10))
                    tk.Label(row,image=qr,bd=0,bg=panel).pack(side=start)
                    links=tk.Frame(row,bg=row['bg'])
                    links.pack(side=start,padx=self.px(14))
                    tk.Label(links,text=heading,bg=row['bg'],fg=WHITE,font=self.font(14,True),wraplength=self.px(340)).pack(pady=(0,self.px(6)))
                    tk.Button(links,text='Ko-fi  ·  AXZEN',image=self.cup,compound='left',command=self.support,
                              cursor='hand2',bg='#ff6433',fg='#23100a',activebackground='#ff865e',
                              font=self.font(13,True),relief='flat',bd=0,padx=self.px(12),pady=self.px(7)).pack(anchor='center')
                    tk.Label(links,text=body,bg=row['bg'],fg=MUTED,font=self.font(12)).pack(pady=self.px(6))
                    box.window_create('end',window=row)
                    box.insert('end','\n')
                    continue
                if body:
                    box.insert('end',body+'\n')
            if self.rtl and page in list(pages)[:2]:
                box.tag_add('rtl','1.0','end')
            for url in (PROJECT_URL,TERMS_URL,DOWNLOAD_URL):
                pos=box.search(url,'1.0',stopindex='end')
                if pos:
                    box.tag_add('url:'+url,pos,f'{pos}+{len(url)}c')
            box.yview_moveto(0)
            box.configure(state='disabled')
        for col in range(4):
            tabs.grid_columnconfigure(col,weight=1,uniform='tabs')
        for i,name in enumerate(pages):
            button=tk.Button(tabs,text=name,command=lambda page=name:select(page),
                font=self.font(14,True),relief='flat',bd=0,cursor='hand2',
                activebackground=panel,activeforeground=GREEN,padx=self.px(16),pady=self.px(9))
            button.configure(font=self.font(12,True),wraplength=self.px(140),padx=self.px(2),pady=self.px(6))
            button.grid(row=0,column=3-i if self.rtl else i,sticky='nsew')
            buttons[name]=button
        select(next(iter(pages)))
        dlg.bind('<Escape>',lambda e:dlg.destroy())
        dlg.focus_set()

    def close(self):
        if not self.busy:
            self.root.destroy()


if __name__=='__main__':
    if os.name=='nt':
        ctypes.windll.user32.SetProcessDPIAware()
    app=tk.Tk()
    Window(app)
    app.mainloop()

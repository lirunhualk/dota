"""Actual keyboard navigation after command-HUD activation, without injecting DOM events."""
import argparse,ctypes,json
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
class NativeMouse:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XFlush.argtypes=[ctypes.c_void_p];self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def move(self,x,y):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,x,y,0);self.x11.XFlush(self.d)
    def click(self,button):
        b=3 if button=="right" else 1
        assert self.xtest.XTestFakeButtonEvent(self.d,b,1,0);self.x11.XFlush(self.d)
        assert self.xtest.XTestFakeButtonEvent(self.d,b,0,0);self.x11.XFlush(self.d)
    def close(self):self.x11.XCloseDisplay(self.d)

def scenario(b,url,w,h,smooth,baseline,mouse):
    ctx=b.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=2)
    # Upstream passive capture sees the trusted physical event before the
    # existing document listener intentionally stops propagation for lock.
    ctx.add_init_script("""window.relays=[];for(const n of ['mousedown','mouseup','click'])window.addEventListener(n,e=>window.relays.push({n,trusted:e.isTrusted,detail:e.detail,target:e.target?.dataset?.testid||e.target?.tagName}),{capture:true,passive:true})""")
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player')
        assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        canvas=p.get_by_test_id('battle-canvas');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def focus():return p.evaluate("document.activeElement?.dataset?.testid||document.activeElement?.getAttribute('aria-label')||document.activeElement?.tagName")
        def goto(id):
            canvas.focus()
            route=[]
            for _ in range(40):
                p.keyboard.press('Tab');route.append(focus())
                if route[-1]==id:return route
            raise AssertionError((id,route))
        def expected(id):
            route=goto(id);p.keyboard.press('Tab');next_id=focus();p.keyboard.press('Shift+Tab');assert focus()==id,(id,route,next_id,focus())
            return route,next_id
        def statecheck(id,before):
            after=snap();assert all(after[k]==before[k] for k in ['tick','time','player','camera','timeScale']),id
            if id=='attack-move-toggle':expect(banner).to_contain_text('攻击移动');assert after['order']==before['order']
            elif id=='move-target-toggle':expect(banner).to_contain_text('强制移动');assert after['order']==before['order']
            elif id=='hold-position':assert after['order']['type']=='hold',after['order'];expect(banner).to_have_count(0)
            else:assert after['order']=={'type':'idle'},after['order'];expect(banner).to_have_count(0)
            return after
        p.evaluate("""window.commands=[];for(const n of ['keydown','keyup','click','pointerdown','focusin'])document.addEventListener(n,e=>{if(e.isTrusted)window.commands.push({n,key:e.key??null,detail:e.detail??null,pointer:e.pointerType??null,target:e.target?.dataset?.testid||e.target?.getAttribute?.('aria-label')||e.target?.tagName})},true)""")
        for id in ['attack-move-toggle','move-target-toggle','hold-position','stop-command']:
            for key in ['Enter','Space']:
                canvas.focus();p.keyboard.press('Escape');expect(banner).to_have_count(0)
                if id=='stop-command':p.keyboard.press('h');assert snap()['order']['type']=='hold'
                route,next_id=expected(id);before=snap();p.evaluate('window.commands=[]');p.keyboard.press(key)
                after=statecheck(id,before);actual_focus=focus();events=p.evaluate('window.commands')
                assert any(e['n']=='click' and e['detail']==0 and e['target']==id for e in events),events
                p.keyboard.press('Tab');actual_next=focus()
                if baseline:assert actual_focus=='battle-canvas' and actual_next!=next_id,(id,actual_focus,actual_next,next_id)
                else:assert actual_focus==id and actual_next==next_id,(id,actual_focus,actual_next,next_id)
                if not baseline and id in ('attack-move-toggle','move-target-toggle'):
                    p.keyboard.press('Shift+Tab');assert focus()==id
                    frozen=snap();p.keyboard.press(key);expect(banner).to_have_count(0)
                    assert focus()==id and all(snap()[k]==frozen[k] for k in ('tick','time','player','order','camera','timeScale'))
                    p.keyboard.press('Tab');assert focus()==next_id
                print(json.dumps({'viewport':[w,h],'smooth':smooth,'control':id,'activation':key,'route':route,'expectedNext':next_id,'focusAfter':actual_focus,'nextAfter':actual_next,'order':after['order'],'trusted':events},ensure_ascii=False),flush=True)
            for method in ['mouse','touch']:
                canvas.focus();p.keyboard.press('Escape');expect(banner).to_have_count(0)
                if id=='stop-command':p.keyboard.press('h');assert snap()['order']['type']=='hold'
                before=snap();p.evaluate('window.commands=[]');button=p.get_by_test_id(id)
                if method=='mouse':button.click()
                else:button.tap()
                after=statecheck(id,before);actual_focus=focus();events=p.evaluate('window.commands')
                assert any(e['n']=='click' and e['detail']>=1 and e['target']==id for e in events),events
                assert actual_focus=='battle-canvas',(id,method,actual_focus,events)
                print(json.dumps({'viewport':[w,h],'smooth':smooth,'control':id,'activation':method,'focusAfter':actual_focus,'order':after['order'],'trusted':events},ensure_ascii=False),flush=True)
        # Direct battlefield shortcuts still use original native focus/aim.
        for id,key in [('attack-move-toggle','a'),('move-target-toggle','m'),('hold-position','h'),('stop-command','s')]:
            canvas.focus();p.keyboard.press('Escape');expect(banner).to_have_count(0)
            if key=='s':p.keyboard.press('h');assert snap()['order']['type']=='hold'
            before=snap();p.keyboard.press(key);after=statecheck(id,before);assert focus()=='battle-canvas'
            print(json.dumps({'viewport':[w,h],'smooth':smooth,'control':id,'activation':'direct','focusAfter':focus(),'order':after['order']},ensure_ascii=False),flush=True)
        canvas.focus();p.keyboard.press('Escape')
        p.get_by_test_id('pointer-lock-toggle').click()
        p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
        p.evaluate('window.relays=[]')
        for id in ['attack-move-toggle','move-target-toggle','hold-position','stop-command']:
            if banner.is_visible():p.keyboard.press('Escape');p.wait_for_function('document.pointerLockElement===null&&!window.__TRILANE_TEST__.snapshot().pointerLocked');p.get_by_test_id('pointer-lock-toggle').click();p.wait_for_function('document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked')
            if id=='stop-command':canvas.focus();p.keyboard.press('h');assert snap()['order']['type']=='hold'
            button=p.get_by_test_id(id);box=button.bounding_box();x=round(box['x']+box['width']/2);y=round(box['y']+box['height']/2)
            for _ in range(18):
                cursor=snap()['cursor'];assert cursor
                dx=x-cursor['x'];dy=y-cursor['y']
                if abs(dx)<=2 and abs(dy)<=2:break
                mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(70)
            cursor=snap()['cursor'];assert abs(cursor['x']-x)<=3 and abs(cursor['y']-y)<=3,cursor
            assert p.evaluate("([x,y,id])=>document.elementFromPoint(x,y)?.closest('button')?.dataset?.testid===id",[cursor['x'],cursor['y'],id])
            p.wait_for_timeout(120);before=snap();p.evaluate('window.relays=[]');mouse.click('left');p.wait_for_timeout(120)
            after=statecheck(id,before);assert focus()=='battle-canvas' and after['pointerLocked'];ev=p.evaluate('window.relays')
            assert any(e['trusted'] and e['n']=='mousedown' for e in ev) and any(not e['trusted'] and e['n']=='click' and e['detail']==1 and e['target']==id for e in ev),ev
            print(json.dumps({'viewport':[w,h],'smooth':smooth,'control':id,'activation':'locked','focusAfter':focus(),'order':after['order'],'actualNativeRelay':ev},ensure_ascii=False),flush=True)
        assert not errors,errors
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args();mouse=NativeMouse()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in SIZES:scenario(b,a.url,w,h,a.smooth,a.baseline,mouse)
        finally:b.close();mouse.close()

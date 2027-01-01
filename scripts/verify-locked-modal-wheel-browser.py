"""Real X11 wheel while the virtual cursor is over a modal under native pointer lock."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1368,500),(1024,650),(390,844),(320,500)]
class NativeMouse:
    def __init__(self):
        self.x11=ctypes.CDLL('libX11.so.6');self.xtest=ctypes.CDLL('libXtst.so.6')
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XFlush.argtypes=[ctypes.c_void_p];self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def move(self,x,y):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,x,y,0);self.x11.XFlush(self.d)
    def click(self):
        assert self.xtest.XTestFakeButtonEvent(self.d,1,1,0);self.x11.XFlush(self.d)
        assert self.xtest.XTestFakeButtonEvent(self.d,1,0,0);self.x11.XFlush(self.d)
    def wheel(self,down,count=3):
        button=5 if down else 4
        for _ in range(count):
            assert self.xtest.XTestFakeButtonEvent(self.d,button,1,0)
            assert self.xtest.XTestFakeButtonEvent(self.d,button,0,0)
        self.x11.XFlush(self.d)
    def close(self):self.x11.XCloseDisplay(self.d)

def scenario(browser,mouse,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').click();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').click();p.get_by_test_id('start-game').click()
        p.wait_for_function('document.pointerLockElement!==null&&window.__TRILANE_TEST__.snapshot()?.pointerLocked');p.keyboard.press('p');expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        cv=p.get_by_test_id('battle-canvas');assert cv.evaluate('(e,cap)=>e.width===Math.round(e.getBoundingClientRect().width*cap)&&window.devicePixelRatio===2',1.35 if smooth else 2)
        p.evaluate("""window.r98wheel=[];window.r98Moves=[];window.addEventListener('mousemove',e=>{if(e.isTrusted)window.r98Moves.push({x:e.clientX,y:e.clientY,dx:e.movementX,dy:e.movementY,locked:!!document.pointerLockElement})},true);window.addEventListener('wheel',e=>{if(e.isTrusted)window.r98wheel.push({target:e.target?.dataset?.testid||e.target?.tagName,locked:!!document.pointerLockElement,x:e.clientX,y:e.clientY,dy:e.deltaY,dx:e.deltaX,mode:e.deltaMode,ctrl:e.ctrlKey,cancelable:e.cancelable,prevented:e.defaultPrevented,ts:performance.now()})},false)""")
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot()')
        def stable(a,b):assert all(a[k]==b[k] for k in ('tick','time','player','order','camera','timeScale','pointerLocked')),[k for k in ('tick','time','player','order','camera','timeScale','pointerLocked') if a[k]!=b[k]]
        def virtual(x,y):
            for _ in range(18):
                cur=snap()['cursor'];assert cur
                dx=x-cur['x'];dy=y-cur['y']
                if abs(dx)<=2 and abs(dy)<=2:break
                mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(70)
            cur=snap()['cursor'];assert abs(cur['x']-x)<=3 and abs(cur['y']-y)<=3,(cur,x,y);return cur['x'],cur['y']
        def point(x,y,locked):
            if locked:return virtual(x,y)
            p.mouse.move(x,y);p.wait_for_timeout(80)
            # Both exact parent and candidate had a post-unlock CDP wheel
            # with no scroll event. Reacquire the actual physical pointer
            # and verify trusted movement before ordinary unlocked input.
            p.evaluate('window.r98Moves=[]');mouse.move(5,4);p.wait_for_timeout(100)
            xy=virtual(x,y);moves=p.evaluate('window.r98Moves');assert any(not e['locked'] and (e['dx'] or e['dy']) for e in moves),moves
            return xy
        def click(loc,locked):
            if locked:
                r=loc.bounding_box();assert r;xy=virtual(r['x']+r['width']/2,r['y']+r['height']/2);assert loc.evaluate('(e,p)=>e.contains(document.elementFromPoint(...p))',xy),xy
                mouse.click()
            else:loc.click()
        def scroll(d,down,locked,amount=3,physical=False):
            before=d.evaluate('e=>e.scrollTop');p.evaluate('window.r98wheel=[]')
            if locked or physical:mouse.wheel(down,amount)
            else:p.mouse.wheel(0,(1 if down else -1)*120*amount)
            p.wait_for_timeout(450);after=d.evaluate('e=>e.scrollTop');events=p.evaluate('window.r98wheel')
            assert events and any(e['dy']>0 if down else e['dy']<0 for e in events) and all(e['locked']==locked for e in events),events
            return before,after,events
        def exact_locked(d,initial,actual,events,limit,inside):
            if baseline:return
            assert all(e['mode']==0 and e['cancelable'] and e['prevented'] and e['dx']==0 and not e['ctrl'] for e in events),events
            delta=sum(e['dy'] for e in events) if inside else 0
            assert abs(actual-max(0,min(limit,initial+delta)))<1.5,(initial,actual,delta,limit,events)
        def meridian(d,locked,limit,down,inside=True,physical=False):
            goal=limit if down else 0;log=[]
            for _ in range(40):
                before=d.evaluate('e=>e.scrollTop')
                if abs(before-goal)<2:return before,log
                count=min(12,max(1,math.ceil(abs(before-goal)/60)+1))
                a,b,ev=scroll(d,down,locked,count,physical)
                if locked and not baseline:exact_locked(d,a,b,ev,limit,inside)
                log.append({'before':a,'after':b,'delivered':sum(e['dy'] for e in ev)})
                if abs(b-a)<.1:break
            return d.evaluate('e=>e.scrollTop'),log
        rows=[]
        for locked in (True,False):
            if not locked:
                cv.focus();p.keyboard.press('Escape');p.wait_for_function('document.pointerLockElement===null&&!window.__TRILANE_TEST__.snapshot().pointerLocked')
            for name in ('shop','help','scoreboard'):
                cv.focus()
                if name=='shop':p.keyboard.press('b');d=p.get_by_test_id('shop-dialog');close=d.get_by_role('button',name='关闭 B / Esc')
                elif name=='scoreboard':p.keyboard.press('t');d=p.get_by_test_id('scoreboard-dialog');close=p.get_by_test_id('scoreboard-close')
                else:click(p.get_by_role('button',name='打开操作说明'),locked);d=p.get_by_role('dialog',name='战场操作');close=d.get_by_role('button',name='返回游戏 Esc')
                expect(d).to_be_visible();p.wait_for_timeout(130)
                assert snap()['pointerLocked']==locked and snap()['timeScale']==.5
                metrics=d.evaluate("e=>({top:e.scrollTop,sh:e.scrollHeight,ch:e.clientHeight,overflow:getComputedStyle(e).overflowY})")
                assert metrics['top']<2 and metrics['overflow']=='auto',metrics
                limit=metrics['sh']-metrics['ch'];b=d.bounding_box();assert b
                xy=point(b['x']+b['width']*.5,b['y']+b['height']*.65,locked)
                assert d.evaluate('(e,p)=>e.contains(document.elementFromPoint(...p))',xy),xy
                frozen=snap();down0,down1,events=scroll(d,True,locked);stable(frozen,snap())
                up0,up1,up_events=scroll(d,False,locked);stable(frozen,snap())
                if limit>20 and not locked:
                    assert down1>20 and up1<2,(name,locked,limit,down0,down1,up0,up1,events,up_events)
                if locked and not baseline:
                    exact_locked(d,down0,down1,events,limit,True);exact_locked(d,up0,up1,up_events,limit,True)
                    if limit>2:assert down1>min(20,limit)-1 and up0-up1>0,(name,limit,down1,up1)
                elif limit<=2:
                    assert abs(down1-down0)<2 and abs(up1-up0)<2,(name,locked,limit,down1,up1)
                if up1>2:
                    restored,restore_log=meridian(d,locked,limit,False)
                    assert restored<2,(name,restored,restore_log)
                physicalCheck=None
                if not locked:
                    # Independent physical wheel, not a replacement for the
                    # original CDP positive assertion above.
                    p0,p1,pe=scroll(d,True,False,physical=True);p2,p3,pe2=scroll(d,False,False,physical=True)
                    if limit>20:assert p1>20 and p2-p3>0,(name,limit,p0,p1,p2,p3,pe,pe2)
                    elif limit<=2:assert abs(p1-p0)<2 and abs(p3-p2)<2
                    for _ in range(20):
                        if p3<2:break
                        _,p3,_=scroll(d,False,False,physical=True)
                    assert p3<2,(name,p3)
                    physicalCheck={'down':p1-p0,'restoredTop':p3,'events':pe,'upEvents':pe2}
                    stable(frozen,snap())
                # Outside overlay never selects an unrelated modal scroll.
                outside=point(2,h*.52,locked);assert d.evaluate('(e,p)=>!e.contains(document.elementFromPoint(...p))',outside),outside
                out0,out1,out_events=scroll(d,True,locked)
                print(json.dumps({'R98_OBSERVATION':name,'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','locked':locked,'virtualInside':xy,'virtualOutside':outside,'limit':limit,'insideDown':down1-down0,'insideUp':up0-up1,'outsideDown':out1-out0,'insideEvents':events,'outsideEvents':out_events}),flush=True)
                if not (baseline and locked):assert abs(out1-out0)<2,(name,out0,out1,out_events)
                if locked and not baseline:exact_locked(d,out0,out1,out_events,limit,False)
                if not locked:
                    px0,px1,pxe=scroll(d,True,False,physical=True);assert abs(px1-px0)<2,(name,px0,px1,pxe)
                    physicalCheck['outside']=px1-px0;physicalCheck['outsideEvents']=pxe
                stable(frozen,snap())
                if out1>2:
                    restored,restore_log=meridian(d,locked,limit,False,False);assert restored<2,(name,restored,restore_log)
                if limit>2 and (not (baseline and locked) or down1>0):
                    point(b['x']+b['width']*.5,b['y']+b['height']*.65,locked)
                    bottom,down_log=meridian(d,locked,limit,True);assert abs(bottom-limit)<2,(name,limit,bottom,down_log)
                    top,up_log=meridian(d,locked,limit,False);assert top<2,(name,top,up_log)
                    if not locked:
                        physical_bottom,pdown=meridian(d,False,limit,True,physical=True);assert abs(physical_bottom-limit)<2,(name,physical_bottom,limit,pdown)
                        physical_top,pup=meridian(d,False,limit,False,physical=True);assert physical_top<2,(name,physical_top,pup)
                        physicalCheck['bottom']=physical_bottom;physicalCheck['top']=physical_top;physicalCheck['boundaryDown']=pdown;physicalCheck['boundaryUp']=pup
                    stable(frozen,snap())
                else:bottom=None;down_log=[];up_log=[]
                # Actual header close remains accessible and native focus returns.
                click(close,locked);expect(d).to_have_count(0);assert snap()['pointerLocked']==locked
                rows.append({'modal':name,'locked':locked,'overflow':limit,'scrollDown':down1-down0,'scrollUp':up0-up1,'outside':out1-out0,'virtualInside':xy,'virtualOutside':outside,'bottom':bottom,'physicalUnlocked':physicalCheck,'boundaryDown':down_log,'boundaryUp':up_log,'events':events,'upEvents':up_events,'outsideEvents':out_events})
            if locked:
                point(w*.51,h*.43,True);state=snap();p.evaluate('window.r98wheel=[]');mouse.wheel(True);p.wait_for_timeout(450);stable(state,snap());assert p.evaluate('window.r98wheel.length')>0
        assert not errors,errors
        return {'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','baseline':baseline,'cases':rows,'pageErrors':errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--baseline',action='store_true');ap.add_argument('--smooth',action='store_true');a=ap.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=['--no-sandbox','--disable-dev-shm-usage'])
            try:
                for w,h in SIZES:print(json.dumps(scenario(b,mouse,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
            finally:b.close()
    finally:mouse.close()
if __name__=='__main__':main()

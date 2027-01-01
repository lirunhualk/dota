"""Actual pending A/M minimap hover versus authoritative committed ground destination."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect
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


def scenario(b,mouse,url,w,h,smooth,mode,baseline):
    ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,has_touch=True);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        c=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');banner=p.get_by_test_id('targeting-status')
        locked=mode=='locked'
        if locked:p.get_by_test_id('pointer-lock-toggle').click();p.wait_for_function('document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def point(x,y):
            x=round(x);y=round(y)
            if locked:
                for _ in range(18):
                    q=snap()['cursor'];dx=x-q['x'];dy=y-q['y']
                    if abs(dx)<.5 and abs(dy)<.5:break
                    mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(70)
                q=snap()['cursor'];assert abs(q['x']-x)<=2 and abs(q['y']-y)<=2,(q,x,y)
                pos=[q['x'],q['y']]
            else:p.mouse.move(x,y);pos=[x,y]
            p.wait_for_timeout(170);return pos
        def map_point(fx,fy):
            r=mm.bounding_box();xy=point(min(r['x']+r['width']*fx,math.floor(r['x']+r['width']-1)),min(r['y']+r['height']*fy,math.floor(r['y']+r['height']-1)))
            assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),(xy,r)
            return xy
        def click(pos,button='left'):
            if locked:mouse.click(button)
            elif mode=='touch':assert button=='left';p.touchscreen.tap(*pos)
            else:p.mouse.click(*pos,button=button)
            p.wait_for_timeout(180)
        def expected(pos):
            r=mm.bounding_box();x=(pos[0]-r['x'])/r['width']*3200;y=(pos[1]-r['y'])/r['height']*2200;d={'x':max(24,min(3176,x)),'y':max(24,min(2176,y))}
            return d,[(d['x']/3200)*r['width'],(d['y']/2200)*r['height']]
        def pixels(z):
            return mm.evaluate("""(cv,z)=>{const r=cv.getBoundingClientRect(),sx=cv.width/r.width,sy=cv.height/r.height,l=Math.max(0,Math.floor((z[0]-10)*sx)),t=Math.max(0,Math.floor((z[1]-10)*sy)),rr=Math.min(cv.width,Math.ceil((z[0]+10)*sx)),bb=Math.min(cv.height,Math.ceil((z[1]+10)*sy)),im=cv.getContext('2d').getImageData(l,t,rr-l,bb-t),out={scale:sx,paleM:0,paleA:0,cyan:0,orange:0,samples:0};
              for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++){const dx=(l+x+.5)/sx-z[0],dy=(t+y+.5)/sy-z[1],dist=Math.hypot(dx,dy),i=(y*im.width+x)*4,[R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]];
                if(dist>11)continue;out.samples++;if(R>=175&&G>=225&&B>=220&&G-R>=17&&G-R<=65)out.paleM++;if(R>=225&&G>=205&&B>=165&&R-G>8&&G-B>15)out.paleA++;if(R<145&&G>175&&B>175)out.cyan++;if(R>210&&G>125&&G<215&&B<145)out.orange++;
              }return out}""",z)
        def same(a,b):assert all(a[k]==b[k] for k in ['tick','time','player','camera','timeScale','order']),[k for k in ['tick','time','player','camera','timeScale','order'] if a[k]!=b[k]]
        # Touch has no hover. Real touch commands on map retain existing exact semantics.
        if mode=='touch':
            reports=[]
            for key,kind in [('m','move'),('a','attackMove')]:
                c.focus();p.keyboard.press(key);expect(banner).to_be_visible()
                r=mm.bounding_box();xy=[round(r['x']+r['width']*.8),round(r['y']+r['height']*.65)]
                assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy)
                d,z=expected(xy);before=snap();click(xy);after=snap();expect(banner).to_have_count(0)
                assert after['order']['type']==kind and math.hypot(after['order']['destination']['x']-d['x'],after['order']['destination']['y']-d['y'])<1e-6
                assert all(after[k]==before[k] for k in ['tick','time','player','camera','timeScale'])
                reports.append({'kind':kind,'dest':after['order']['destination']})
            print(json.dumps({'viewport':[w,h],'smooth':smooth,'mode':mode,'baseline':baseline,'realTouchOrders':reports,'errors':errors}),flush=True);return
        reports=[]
        for key,kind,hue in [('m','move','paleM'),('a','attackMove','paleA')]:
            for label,fx,fy in [('interior',.8,.65),('edge',.993,.43)]:
                c.focus();start=map_point(.22,.25);click(start,'right');committed=snap();assert committed['order']['type']=='move'
                xy=map_point(fx,fy);dest,z=expected(xy);base=snap();same(committed,base);before=pixels(z)
                p.keyboard.press(key);expect(banner).to_be_visible();p.wait_for_timeout(180);aim=snap();same(base,aim)
                pending=pixels(z)
                if baseline:assert pending==before,(label,key,pending,before)
                else:assert pending[hue]>=before[hue]+8*pending['scale']**2,(label,key,pending,before)
                # Leave real map, while pending remains; no preview should
                # continue on the minimap and old native order remains.
                center=point(w*.52,h*.48);assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',center),center
                expect(banner).to_be_visible();same(base,snap());assert pixels(z)==before
                # Return to same actual map coordinate; right click cancels,
                # not a replacement ordinary move.
                xy2=map_point(fx,fy);assert xy2==xy,(xy2,xy);p.wait_for_timeout(180);assert pixels(z)==pending
                click(xy2,'right');expect(banner).to_have_count(0);same(base,snap());assert pixels(z)==before
                # Actual new confirmed command uses exactly same native point.
                c.focus();p.keyboard.press(key);expect(banner).to_be_visible();p.wait_for_timeout(140);assert pixels(z)==pending
                click(xy2);expect(banner).to_have_count(0);after=snap();assert after['order']['type']==kind and math.hypot(after['order']['destination']['x']-dest['x'],after['order']['destination']['y']-dest['y'])<1e-6,(after['order'],dest)
                assert all(after[k]==base[k] for k in ['tick','time','player','camera','timeScale'])
                final=pixels(z);assert final['cyan' if key=='m' else 'orange']>before['cyan' if key=='m' else 'orange']+2,(final,before)
                reports.append({'kind':kind,'location':label,'actualCursor':xy,'nativeDestination':dest,'oldOrder':base['order'],'base':before,'pending':pending,'confirmed':final,'camera':after['camera'],'sameNativeTick':after['tick']})
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'mode':mode,'baseline':baseline,'cases':reports,'errors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=['--no-sandbox','--disable-dev-shm-usage'])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:
                    for mode in ['mouse','locked','touch']:scenario(b,mouse,a.url,w,h,a.smooth,mode,a.baseline)
            finally:b.close()
    finally:mouse.close()

"""Actual X11 pointer-lock toggle release and gameplay keyboard focus."""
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
    def button(self,down):
        assert self.xtest.XTestFakeButtonEvent(self.d,1,int(down),0);self.x11.XFlush(self.d)
    def close(self):
        self.button(False);self.x11.XCloseDisplay(self.d)

def scenario(browser,mouse,url,w,h,smooth,baseline,mode):
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def focus():return p.evaluate("document.activeElement?.getAttribute('data-testid')||document.activeElement?.tagName")
    def stable_unlock():p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
    try:
        print(json.dumps({"R86_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").click();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").click();p.get_by_test_id("start-game").click()
        p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        canvas=p.get_by_test_id("battle-canvas");lock=p.get_by_test_id("pointer-lock-toggle");pause=p.get_by_test_id("pause-toggle");banner=p.get_by_test_id("targeting-status")
        expect(canvas).to_be_focused();p.keyboard.press("p");expect(pause).to_contain_text("继续");p.wait_for_timeout(100)
        # Put the map center away from clamps and leave the original idle order.
        before=snap()
        if mode in ["mouse-focused","keyboard"]:
            for _ in range(20):
                if focus()=="pointer-lock-toggle":break
                p.keyboard.press("Tab")
            expect(lock).to_be_focused()
        else:expect(canvas).to_be_focused()
        initialFocus=focus()
        p.evaluate("""window.lockReleaseInputs=[];for(const n of ['mousemove','mousedown','mouseup','click','keydown','pointerlockchange'])window.addEventListener(n,e=>{window.lockReleaseInputs.push({n,trusted:e.isTrusted,locked:!!document.pointerLockElement,detail:e.detail??null,button:e.button??null,dx:e.movementX??null,dy:e.movementY??null,key:e.key??null,target:e.target?.getAttribute?.('data-testid')??e.target?.tagName??null,focus:document.activeElement?.getAttribute('data-testid')??document.activeElement?.tagName??null})},true)""")
        if mode.startswith("mouse"):
            box=lock.bounding_box();assert box
            tx=box["x"]+box["width"]/2;ty=box["y"]+box["height"]/2
            # Real X11 relative movement, adaptive only for actual observed
            # browser DPR/acceleration. No script-dispatched pointer event.
            for _ in range(16):
                cur=snap()["cursor"];assert cur
                dx=tx-cur["x"];dy=ty-cur["y"]
                if abs(dx)<=3 and abs(dy)<=3:break
                mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(100)
            cur=snap()["cursor"];assert abs(tx-cur["x"])<=4 and abs(ty-cur["y"])<=4,(cur,tx,ty)
            assert lock.evaluate("(e,p)=>{const t=document.elementFromPoint(...p);return t===e||e.contains(t)}",[cur["x"],cur["y"]])
            mouse.button(True);p.wait_for_timeout(80);mouse.button(False);stable_unlock()
        elif mode=="keyboard":
            p.keyboard.press("Enter");stable_unlock()
        else:p.keyboard.press("Escape");stable_unlock()
        after=snap();observed=p.evaluate("window.lockReleaseInputs")
        assert before["player"]==after["player"] and before["order"]==after["order"] and before["tick"]==after["tick"] and before["timeScale"]==after["timeScale"]==.5
        # Real release click event, locked trusted physical down/up, and
        # relay detail=1 are distinct from keyboard's native detail=0 click.
        if mode.startswith("mouse"):
            assert any(e["n"]=="mousemove" and e["trusted"] and e["locked"] and (e["dx"] or e["dy"]) for e in observed),observed
            for n in ["mousedown","mouseup"]:assert any(e["n"]==n and e["trusted"] and e["locked"] and e["button"]==0 for e in observed),observed
            assert any(e["n"]=="click" and e["detail"]==1 and e["target"]=="pointer-lock-toggle" for e in observed),observed
        if mode=="keyboard":
            assert any(e["n"]=="click" and e["trusted"] and e["detail"]==0 and e["target"]=="pointer-lock-toggle" for e in observed),observed
            expect(lock).to_be_focused();p.keyboard.press("Tab");assert focus()!="pointer-lock-toggle" and not errors
            return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"initialFocus":initialFocus,"afterFocus":"pointer-lock-toggle","keyboardTabPreserved":True,"orderUnchanged":True,"pageErrors":errors}
        afterFocus=focus()
        p.keyboard.press("p");p.wait_for_timeout(120);pWorked="暂停" in pause.inner_text()
        if pWorked:p.keyboard.press("p");expect(pause).to_contain_text("继续")
        else:expect(pause).to_contain_text("继续");assert snap()["tick"]==after["tick"]
        p.keyboard.press("q");p.wait_for_timeout(100);qWorked=banner.count()==1
        if qWorked:expect(banner).to_contain_text("贯风箭");p.keyboard.press("Escape");expect(banner).to_have_count(0)
        p.keyboard.press("a");p.wait_for_timeout(100);aWorked=banner.count()==1
        if aWorked:expect(banner).to_contain_text("攻击移动");p.keyboard.press("Escape");expect(banner).to_have_count(0)
        p.keyboard.press("h");p.wait_for_timeout(100);hWorked=snap()["order"]["type"]=="hold"
        works=[pWorked,qWorked,aWorked,hWorked]
        assert all(works) or not any(works),(afterFocus,works)
        if not baseline or mode=="escape":assert afterFocus=="battle-canvas" and all(works),(afterFocus,works)
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"initialFocus":initialFocus,"afterFocus":afterFocus,"keysP_Q_A_H":works,"nativeRelease":True,"orderUnchangedBeforeKeys":True,"pageErrors":errors}
    finally:mouse.button(False);ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:
                    for mode in ["mouse-normal","mouse-focused","keyboard","escape"]:
                        print(json.dumps(scenario(b,mouse,a.url,w,h,a.smooth,a.baseline,mode),ensure_ascii=False),flush=True)
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

"""Actual ordinary return to fountain and keyboard resume, not injected events."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect
HOME={"x":245,"y":1970}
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


def scenario(b,mouse,url,w,h,smooth,mode,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def focus():return p.evaluate("document.activeElement?.dataset?.testid||document.activeElement?.getAttribute('aria-label')||document.activeElement?.tagName")
    def physical(loc):
        if mode=="touch":loc.tap()
        elif mode=="locked":
            box=loc.bounding_box();assert box
            x=box["x"]+box["width"]/2;y=box["y"]+box["height"]/2
            for _ in range(18):
                cur=snap()["cursor"];assert cur;dx=x-cur["x"];dy=y-cur["y"]
                if abs(dx)<=2 and abs(dy)<=2:break
                mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(90)
            cur=snap()["cursor"];assert abs(x-cur["x"])<=4 and abs(y-cur["y"])<=4,(cur,x,y)
            assert loc.evaluate("(e,p)=>{const t=document.elementFromPoint(...p);return t===e||e.contains(t)}",[cur["x"],cur["y"]])
            mouse.button(True);p.wait_for_timeout(60);mouse.button(False);p.wait_for_timeout(120)
        else:loc.click()
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");move=p.get_by_test_id("move-target-toggle");banner=p.get_by_test_id("targeting-status")
        opener=p.get_by_test_id("shop-toggle");dialog=p.get_by_test_id("shop-dialog");ret=p.get_by_test_id("return-to-shop");close=dialog.get_by_role("button",name="关闭 B / Esc",exact=True)
        move.tap();expect(banner).to_contain_text("强制移动");box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*1000/3200,box["y"]+box["height"]*1500/2200)
        p.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
        p.evaluate("window.__TRILANE_TEST__.advanceSeconds(8)");p.wait_for_timeout(150);s=snap()
        assert s["player"]["alive"] and math.hypot(s["player"]["position"]["x"]-HOME["x"],s["player"]["position"]["y"]-HOME["y"])>360,s["player"]
        if mode=="locked":p.get_by_test_id("pointer-lock-toggle").click();p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
        p.evaluate("""window.r102=[];for(const n of ['mousedown','mouseup','click','keydown','focusin'])window.addEventListener(n,e=>{const t=e.target?.closest?.('button')||e.target;window.r102.push({n,trusted:e.isTrusted,locked:!!document.pointerLockElement,detail:e.detail??null,key:e.key??null,target:t?.dataset?.testid||t?.getAttribute?.('aria-label')||t?.textContent?.trim()||t?.tagName,focus:document.activeElement?.dataset?.testid||document.activeElement?.tagName})},true)""")
        def open_shop():
            if mode=="locked":
                c.focus()
                for _ in range(50):
                    if focus()=="shop-toggle":break
                    p.keyboard.press("Tab")
                assert focus()=="shop-toggle",focus()
            physical(opener);expect(dialog).to_be_visible();expect(p.get_by_test_id("shop-access-state")).to_have_attribute("data-status","out-of-range");expect(ret).to_be_visible()
        # Normal pointer close exact negative control; retain same underlying state.
        open_shop();before=snap()
        if mode=="keyboard":p.keyboard.press("Enter")
        else:physical(close)
        expect(dialog).to_have_count(0);p.wait_for_timeout(120);normalFocus=focus()
        assert normalFocus==("shop-toggle" if mode=="keyboard" else "battle-canvas"),(mode,normalFocus)
        after=snap();assert all(after[k]==before[k] for k in ("tick","player","order","timeScale"))
        open_shop();before=snap();p.evaluate("window.r102=[]")
        if mode=="keyboard":
            for _ in range(20):
                if focus()=="return-to-shop":break
                p.keyboard.press("Tab")
            assert focus()=="return-to-shop",focus()
            p.keyboard.press("Enter")
        else:physical(ret)
        expect(dialog).to_have_count(0);p.wait_for_timeout(120);returned=snap();afterFocus=focus();events=p.evaluate("window.r102")
        assert returned["order"]=={"type":"move","destination":HOME},returned["order"]
        assert all(returned[k]==before[k] for k in ("tick","player","timeScale"))
        assert math.hypot(returned["camera"]["x"]-before["camera"]["x"],returned["camera"]["y"]-before["camera"]["y"])<2,(returned["camera"],before["camera"])
        assert returned["pointerLocked"]==(mode=="locked")
        assert any(e["n"]=="click" and e["target"]=="return-to-shop" and e["detail"]==(0 if mode=="keyboard" else 1) and (mode=="locked" or e["trusted"]) for e in events),events
        if mode=="locked":assert any(e["n"]=="mousedown" and e["trusted"] and e["locked"] for e in events),events
        if mode=="keyboard":
            assert afterFocus=="shop-toggle",afterFocus;p.keyboard.press("Tab");assert focus()!="shop-toggle"
            works=None
        else:
            # No artificial canvas focus or click before the actual key.
            p.keyboard.press("s");p.wait_for_timeout(110);stop=snap()["order"]=={"type":"idle"}
            p.keyboard.press("a");p.wait_for_timeout(100);a=banner.is_visible() and "攻击移动" in banner.inner_text()
            if a:physical(p.get_by_test_id("attack-move-toggle"));expect(banner).to_have_count(0)
            p.keyboard.press("m");p.wait_for_timeout(100);m=banner.is_visible() and "强制移动" in banner.inner_text()
            if m:physical(move);expect(banner).to_have_count(0)
            p.keyboard.press("p");p.wait_for_timeout(120);pw="暂停" in pause.inner_text()
            if pw:p.keyboard.press("p");expect(pause).to_contain_text("继续")
            works=[stop,a,m,pw]
            if baseline:assert afterFocus=="shop-toggle" and works==[False]*4,(mode,afterFocus,works)
            else:assert afterFocus=="battle-canvas" and works==[True]*4,(mode,afterFocus,works)
        print(json.dumps({"viewport":[w,h],"smooth":smooth,"mode":mode,"normalCloseFocus":normalFocus,"returnFocus":afterFocus,"nativeReturn":returned["order"],"keysS_A_M_P":works,"actualDistance":math.hypot(before["player"]["position"]["x"]-HOME["x"],before["player"]["position"]["y"]-HOME["y"]),"nativeFrozen":True,"trustedInputs":events,"pageErrors":errors},ensure_ascii=False),flush=True)
        assert not errors,errors
    finally:mouse.button(False);ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--smooth",action="store_true");ap.add_argument("--baseline",action="store_true");a=ap.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:
                    for mode in ["mouse","touch","locked","keyboard"]:scenario(b,mouse,a.url,w,h,a.smooth,mode,a.baseline)
            finally:b.close()
    finally:mouse.close()

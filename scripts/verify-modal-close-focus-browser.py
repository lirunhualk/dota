"""Real pointer-origin modal close returns to gameplay; keyboard stays accessible."""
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
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=mode!="locked")
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    touch=w==390 and mode!="locked"
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def active(loc):return loc.evaluate("e=>document.activeElement===e")
    def focus():return p.evaluate("document.activeElement?.getAttribute('data-testid')||document.activeElement?.getAttribute('aria-label')||document.activeElement?.tagName")
    def click(loc):
        if touch:loc.tap()
        else:loc.click()
    def locked_click(loc):
        b=loc.bounding_box();assert b
        tx=b["x"]+b["width"]/2;ty=b["y"]+b["height"]/2
        for _ in range(16):
            cur=snap()["cursor"];assert cur
            dx=tx-cur["x"];dy=ty-cur["y"]
            if abs(dx)<=3 and abs(dy)<=3:break
            mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(90)
        cur=snap()["cursor"];assert abs(tx-cur["x"])<=4 and abs(ty-cur["y"])<=4,(cur,tx,ty)
        assert loc.evaluate("(e,p)=>{const t=document.elementFromPoint(...p);return t===e||e.contains(t)}",[cur["x"],cur["y"]])
        mouse.button(True);p.wait_for_timeout(70);mouse.button(False);p.wait_for_timeout(100)
    def reset_observed():p.evaluate("window.r87Inputs=[]")
    def inputs():return p.evaluate("window.r87Inputs")
    try:
        print(json.dumps({"R87_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:click(p.get_by_test_id("display-quality-menu"));expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        click(p.get_by_test_id("hero-ranger"))
        start=p.get_by_test_id("start-game")
        if mode=="locked":start.click();p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        else:start.tap();p.wait_for_function("document.pointerLockElement===null && window.__TRILANE_TEST__.snapshot()?.player")
        canvas=p.get_by_test_id("battle-canvas");pause=p.get_by_test_id("pause-toggle");banner=p.get_by_test_id("targeting-status")
        if mode=="locked":expect(canvas).to_be_focused();p.keyboard.press("p")
        else:click(pause)
        expect(pause).to_contain_text("继续");p.wait_for_timeout(120)
        p.evaluate("""window.r87Inputs=[];for(const n of ['mousemove','mousedown','mouseup','click','keydown'])window.addEventListener(n,e=>{const t=e.target?.closest?.('button')||e.target;window.r87Inputs.push({n,trusted:e.isTrusted,locked:!!document.pointerLockElement,detail:e.detail??null,button:e.button??null,dx:e.movementX??null,dy:e.movementY??null,key:e.key??null,target:t?.getAttribute?.('data-testid')||t?.getAttribute?.('aria-label')||t?.textContent?.trim()||t?.tagName||null,focus:document.activeElement?.getAttribute('data-testid')||document.activeElement?.tagName})},true)""")
        cases=[
            ("shop",p.get_by_test_id("shop-toggle"),p.get_by_test_id("shop-dialog"),"关闭 B / Esc","b"),
            ("scoreboard",p.get_by_test_id("scoreboard-toggle"),p.get_by_test_id("scoreboard-dialog"),"返回 T / Esc","t"),
            ("help",p.get_by_role("button",name="打开操作说明",exact=True),p.get_by_role("dialog",name="战场操作"),"返回游戏 Esc","Escape"),
        ]
        def focus_canvas():
            if mode=="locked":
                # Actual left press on a blank unarmed battle area; no move or attack.
                b=canvas.bounding_box();assert b
                x,y=b["x"]+b["width"]*.45,b["y"]+b["height"]*.43
                for _ in range(16):
                    cur=snap()["cursor"];dx=x-cur["x"];dy=y-cur["y"]
                    if abs(dx)<=3 and abs(dy)<=3:break
                    mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(80)
                cur=snap()["cursor"];assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",[cur["x"],cur["y"]])
                mouse.button(True);p.wait_for_timeout(60);mouse.button(False);p.wait_for_timeout(100)
            else:
                b=canvas.bounding_box();x,y=b["x"]+b["width"]*.45,b["y"]+b["height"]*.43
                assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",[x,y])
                if touch:p.touchscreen.tap(x,y)
                else:p.mouse.click(x,y)
            expect(canvas).to_be_focused()
        def open_modal(opener,dialog):
            if mode=="locked":
                # A real keyboard Tab may focus a HUD opener during locked play.
                focus_canvas()
                for _ in range(48):
                    if active(opener):break
                    p.keyboard.press("Tab")
                assert active(opener),(focus(),opener)
                locked_click(opener)
            else:click(opener)
            expect(dialog).to_be_visible()
        def compare(before):
            after=snap()
            assert before["player"]==after["player"] and before["order"]==after["order"] and before["tick"]==after["tick"] and before["timeScale"]==after["timeScale"]==.5
            assert math.hypot(before["camera"]["x"]-after["camera"]["x"],before["camera"]["y"]-after["camera"]["y"])<2
            assert after["pointerLocked"]==(mode=="locked")
        def test_keys():
            p.keyboard.press("p");p.wait_for_timeout(120);pw="暂停" in pause.inner_text()
            if pw:p.keyboard.press("p");expect(pause).to_contain_text("继续")
            else:expect(pause).to_contain_text("继续")
            p.keyboard.press("q");p.wait_for_timeout(90);qw=banner.count()==1
            if qw:expect(banner).to_contain_text("贯风箭");p.keyboard.press("Escape");expect(banner).to_have_count(0)
            p.keyboard.press("a");p.wait_for_timeout(90);aw=banner.count()==1
            if aw:expect(banner).to_contain_text("攻击移动");p.keyboard.press("Escape");expect(banner).to_have_count(0)
            p.keyboard.press("h");p.wait_for_timeout(100);hw=snap()["order"]["type"]=="hold"
            return [pw,qw,aw,hw]
        results=[]
        for name,opener,dialog,closeName,shortcut in cases:
            open_modal(opener,dialog);close=dialog.get_by_role("button",name=closeName,exact=True);expect(close).to_be_focused()
            before=snap();reset_observed()
            if mode=="keyboard":
                p.keyboard.press("Enter");expect(dialog).to_have_count(0);p.wait_for_timeout(100);compare(before)
                assert active(opener),(focus(),name)
                assert any(e["n"]=="click" and e["trusted"] and e["detail"]==0 for e in inputs()),inputs()
                p.keyboard.press("Tab");assert not active(opener)
                open_modal(opener,dialog);before=snap();p.keyboard.press(shortcut);expect(dialog).to_have_count(0);p.wait_for_timeout(100);compare(before)
                if name in ("shop","scoreboard"):expect(canvas).to_be_focused()
                else:assert active(opener),(focus(),name)
                results.append({"modal":name,"enterOpenerFocus":True,"tabNavigation":True,"shortcutFocusPreserved":True})
                focus_canvas();continue
            if mode=="locked":locked_click(close)
            else:click(close)
            expect(dialog).to_have_count(0);p.wait_for_timeout(100);compare(before)
            events=inputs()
            assert any(e["n"]=="click" and e["detail"]==1 and (mode=="locked" or e["trusted"]) for e in events),events
            if mode=="locked":
                for n in ["mousedown","mouseup"]:assert any(e["n"]==n and e["trusted"] and e["locked"] and e["button"]==0 for e in events),events
            afterFocus=focus()
            # Esc while locked releases native lock; use ordinary repeated
            # Q/A buttons to cancel pending aim, never force lock changes.
            if mode=="locked":
                p.keyboard.press("p");p.wait_for_timeout(120);pw="暂停" in pause.inner_text()
                if pw:p.keyboard.press("p");expect(pause).to_contain_text("继续")
                p.keyboard.press("q");p.wait_for_timeout(90);qw=banner.count()==1
                if qw:locked_click(p.get_by_test_id("ability-Q"));expect(banner).to_have_count(0)
                p.keyboard.press("a");p.wait_for_timeout(90);aw=banner.count()==1
                if aw:locked_click(p.get_by_test_id("attack-move-toggle"));expect(banner).to_have_count(0)
                p.keyboard.press("h");p.wait_for_timeout(90);hw=snap()["order"]["type"]=="hold"
                works=[pw,qw,aw,hw];assert snap()["pointerLocked"]
            else:works=test_keys()
            assert all(works) or not any(works),(name,mode,afterFocus,works)
            if not baseline:assert afterFocus=="battle-canvas" and all(works),(name,mode,afterFocus,works)
            results.append({"modal":name,"afterFocus":afterFocus,"keysP_Q_A_H":works,"nativeClosePreservesState":True})
            focus_canvas();p.keyboard.press("s");assert snap()["order"]=={"type":"idle"};expect(pause).to_contain_text("继续")
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"modalCases":results,"pageErrors":errors}
    finally:mouse.button(False);ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:
                    for mode in ["pointer","keyboard","locked"]:
                        print(json.dumps(scenario(b,mouse,a.url,w,h,a.smooth,a.baseline,mode),ensure_ascii=False),flush=True)
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

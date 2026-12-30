"""Actual terminal results, keyboard focus confinement and gameplay shortcuts."""
import argparse,ctypes,json
from playwright.sync_api import sync_playwright,expect
class NativeEscape:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p];self.x11.XFlush.argtypes=[ctypes.c_void_p]
        self.x11.XStringToKeysym.argtypes=[ctypes.c_char_p];self.x11.XStringToKeysym.restype=ctypes.c_ulong
        self.x11.XKeysymToKeycode.argtypes=[ctypes.c_void_p,ctypes.c_ulong];self.x11.XKeysymToKeycode.restype=ctypes.c_uint
        self.xtest.XTestFakeKeyEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def press(self):
        k=self.x11.XKeysymToKeycode(self.d,self.x11.XStringToKeysym(b"Escape"));assert k
        assert self.xtest.XTestFakeKeyEvent(self.d,k,1,0);assert self.xtest.XTestFakeKeyEvent(self.d,k,0,0);self.x11.XFlush(self.d)
    def close(self):self.x11.XCloseDisplay(self.d)
def scenario(b,native,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle");p.bring_to_front();ctx.new_cdp_session(p).send("Emulation.setFocusEmulationEnabled",{"enabled":False});p.wait_for_function("document.hasFocus()")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        start=p.get_by_test_id("start-game");p.get_by_test_id("hero-ranger").tap()
        if w==1368:
            p.get_by_test_id("fullscreen-menu").tap();p.wait_for_function("document.fullscreenElement===document.documentElement")
        start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");cb=canvas.bounding_box();p.mouse.click(cb["x"]+cb["width"]*.5,cb["y"]+cb["height"]*.43);expect(canvas).to_be_focused()
        result=p.get_by_test_id("game-result");heading=result.get_by_role("heading",level=2);shop=p.get_by_test_id("shop-dialog")
        restart=result.get_by_test_id("restart-game");back=result.get_by_role("button",name="返回选人")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def fixed(s):return {k:s[k] for k in ["status","tick","time","player","order","timeScale","scoreboard"]}
        def focus():
            return p.evaluate("""()=>{const a=document.activeElement,d=document.querySelector('[data-testid=game-result]');return {id:a?.id??'',test:a?.dataset?.testid??'',tag:a?.tagName??'',text:a?.textContent?.slice(0,40)??'',inside:!!(d&&a&&d.contains(a))}}""")
        def finish():
            p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1800)");p.wait_for_timeout(180)
            s=snap();assert s["status"] in ["victory","defeat"]
            expect(result).to_be_visible();p.wait_for_function("document.pointerLockElement===null");return s
        s=finish();initial=focus()
        if baseline:assert not initial["inside"],initial
        else:expect(heading).to_be_focused();p.keyboard.press("Enter");expect(result).to_be_visible();assert fixed(snap())==fixed(s)
        if w==1368:
            native.press();p.wait_for_function("document.fullscreenElement===null");expect(result).to_be_visible()
        # Actual P from the still-focused canvas used to change pause at end.
        old=pause.inner_text();p.keyboard.press("p");p.wait_for_timeout(140)
        if baseline:assert pause.inner_text()!=old,(initial,focus(),old,pause.inner_text())
        else:assert pause.inner_text()==old
        focus_path=[]
        for _ in range(6):p.keyboard.press("Tab");focus_path.append(focus())
        if baseline:
            assert any(not f["inside"] for f in focus_path),focus_path
            # Reach the actual underlying canvas using real reverse traversal.
            for _ in range(40):
                if focus()["test"]=="battle-canvas":break
                p.keyboard.press("Shift+Tab")
            assert focus()["test"]=="battle-canvas",focus()
            p.keyboard.press("b");expect(shop).to_have_count(1);expect(result).to_be_visible()
            p.keyboard.press("Escape");expect(shop).to_have_count(0)
            # Parent's underlying focus leak is evidence, not a forced DOM action.
            restart.scroll_into_view_if_needed();restart.tap()
        else:
            assert all(f["inside"] for f in focus_path),focus_path
            for _ in range(4):p.keyboard.press("Shift+Tab");assert focus()["inside"],focus()
            for k in ["b","t","q","a","m","h","s","p"]:p.keyboard.press(k)
            expect(shop).to_have_count(0);expect(p.get_by_test_id("scoreboard-dialog")).to_have_count(0)
            assert pause.inner_text()==old and fixed(snap())==fixed(s)
            for _ in range(3):
                if focus()["test"]=="restart-game":break
                p.keyboard.press("Tab")
            expect(restart).to_be_focused();p.keyboard.press("Enter")
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.status==='playing'");expect(result).to_have_count(0)
        ns=snap();assert ns["tick"]<40 and ns["timeScale"]==.5 and ns["player"]["inventory"]==[]
        if not baseline:
            # A keyboard restart restores actual battle input.
            p.wait_for_function("document.activeElement===document.querySelector('[data-testid=battle-canvas]')")
            p.keyboard.press("q");expect(p.get_by_test_id("targeting-status")).to_contain_text("贯风箭")
            p.keyboard.press("Escape");expect(p.get_by_test_id("targeting-status")).to_have_count(0)
        if p.evaluate("document.pointerLockElement!==null"):
            native.press();p.wait_for_function("document.pointerLockElement===null")
        pause.tap();expect(pause).to_contain_text("继续")
        # End a live match while shop was already open; never layer an active
        # shop over/behind result and leak its prior focus.
        p.get_by_test_id("shop-toggle").tap();expect(shop).to_be_visible()
        s2=finish()
        if baseline:expect(shop).to_have_count(1);back.scroll_into_view_if_needed();back.tap()
        else:
            expect(shop).to_have_count(0);expect(heading).to_be_focused()
            p.keyboard.press("Shift+Tab");expect(restart).to_be_focused();p.keyboard.press("Shift+Tab");expect(back).to_be_focused()
            p.keyboard.press("Enter")
        expect(p.get_by_role("heading",name="选择本局英雄")).to_be_visible();expect(result).to_have_count(0)
        expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true" if smooth else "false")
        assert p.evaluate("document.querySelectorAll('[inert]').length===0")
        p.get_by_test_id("hero-arcanist").tap();start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.status==='playing'");expect(result).to_have_count(0)
        assert not errors,errors
        print(json.dumps({"w":w,"h":h,"smooth":smooth,"baseline":baseline,"initialFocus":initial,"tabPath":focus_path,"underlyingPauseChanged":baseline,"underlyingShopOpened":baseline,"priorShopRemained":baseline,"terminalTicks":[s["tick"],s2["tick"]],"nativeFullscreenEscape":w==1368,"restartAndReturn":True,"freshInput":not baseline},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"]);native=NativeEscape()
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,native,args.url,w,h,args.baseline,args.smooth)
        finally:native.close();b.close()

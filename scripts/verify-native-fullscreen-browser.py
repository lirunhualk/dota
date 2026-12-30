"""Actual browser-native fullscreen control, exit and true game inputs."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect
class NativeKeys:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p];self.x11.XFlush.argtypes=[ctypes.c_void_p]
        self.x11.XStringToKeysym.argtypes=[ctypes.c_char_p];self.x11.XStringToKeysym.restype=ctypes.c_ulong
        self.x11.XKeysymToKeycode.argtypes=[ctypes.c_void_p,ctypes.c_ulong];self.x11.XKeysymToKeycode.restype=ctypes.c_uint
        self.xtest.XTestFakeKeyEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def escape(self):
        key=self.x11.XKeysymToKeycode(self.d,self.x11.XStringToKeysym(b"Escape"));assert key
        assert self.xtest.XTestFakeKeyEvent(self.d,key,1,0);assert self.xtest.XTestFakeKeyEvent(self.d,key,0,0);self.x11.XFlush(self.d)
    def move(self,dx,dy):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,dx,dy,0);self.x11.XFlush(self.d)
    def left(self,down):
        assert self.xtest.XTestFakeButtonEvent(self.d,1,int(down),0);self.x11.XFlush(self.d)
    def close(self):self.left(False);self.x11.XCloseDisplay(self.d)

def scenario(b,keys,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle");p.bring_to_front();ctx.new_cdp_session(p).send("Emulation.setFocusEmulationEnabled",{"enabled":False});p.wait_for_function("document.hasFocus()")
        p.evaluate("""window.r68events=[];for(const n of ['fullscreenchange','fullscreenerror','pointerlockchange','pointerdown','click'])document.addEventListener(n,e=>{if(e.isTrusted)window.r68events.push({n,fs:!!document.fullscreenElement,lock:!!document.pointerLockElement,target:e.target?.closest?.('[data-testid]')?.dataset?.testid??'',pointer:e.pointerType??''})},true)""")
        assert p.evaluate("document.fullscreenEnabled && typeof document.documentElement.requestFullscreen==='function' && document.fullscreenElement===null")
        menu=p.get_by_test_id("fullscreen-menu");helpfs=p.get_by_test_id("fullscreen-help");start=p.get_by_test_id("start-game")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap()
        def actual_fs(active):
            p.wait_for_function("v=>(document.fullscreenElement===document.documentElement)===v",arg=active,timeout=7000)
        def ui(loc,active):
            expect(loc).to_have_attribute("aria-pressed","true" if active else "false");expect(loc).to_contain_text("退出全屏" if active else "全屏")
        if baseline:expect(menu).to_have_count(0)
        else:
            expect(menu).to_be_enabled();ui(menu,False)
            menu.tap();actual_fs(True);ui(menu,True)
            # Actual native Escape exits fullscreen rather than merely changing a label.
            keys.escape();actual_fs(False);ui(menu,False)
            menu.tap();actual_fs(True);ui(menu,True)
        start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        actual_fs(not baseline)
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");help_btn=p.get_by_role("button",name="打开操作说明");dialog=p.get_by_role("dialog",name="战场操作");back=p.get_by_role("button",name="返回游戏 Esc");move=p.get_by_test_id("move-target-toggle");a=p.get_by_test_id("attack-move-toggle");q=p.get_by_test_id("ability-Q");banner=p.get_by_test_id("targeting-status")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def fixed(s):return {k:s[k] for k in ["tick","time","timeScale","player","order","scoreboard"]}
        def unchanged(s):assert fixed(snap())==fixed(s),(fixed(s),fixed(snap()))
        def css():
            scale=1.35 if smooth else 1
            p.wait_for_function("scale=>{const e=document.querySelector('[data-testid=battle-canvas]');return e&&e.width===Math.round(e.getBoundingClientRect().width*scale)&&e.height===Math.round(e.getBoundingClientRect().height*scale)}",arg=scale)
            p.wait_for_timeout(180);box=c.bounding_box();assert box and box["width"]>0 and box["height"]>0
            s=snap();assert box["width"]/2-2<=s["camera"]["x"]<=3200-box["width"]/2+2 and box["height"]/2-2<=s["camera"]["y"]<=2200-box["height"]/2+2,(box,s["camera"])
            return [box["width"],box["height"]]
        def map_tap(wx,wy):
            b=mm.bounding_box();p.touchscreen.tap(b["x"]+b["width"]*wx/3200,b["y"]+b["height"]*wy/2200);p.wait_for_timeout(160)
        def native(seconds):
            tick=snap()["tick"];p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n)",seconds);p.wait_for_timeout(160);assert snap()["tick"]-tick==round(seconds*30)
        def open_help():
            help_btn.tap();expect(dialog).to_be_visible()
        def close_help():
            if dialog.is_visible():back.tap();expect(dialog).to_have_count(0)
        initial_css=css();move.tap();map_tap(1800,1050);assert snap()["order"]["type"]=="move";startpos=snap()["player"]["position"];native(3)
        now=snap()["player"]["position"];assert math.hypot(now["x"]-startpos["x"],now["y"]-startpos["y"])>300
        map_tap(1600,1100);state=snap();open_help();unchanged(state)
        if baseline:expect(helpfs).to_have_count(0)
        else:
            ui(helpfs,True);helpfs.tap();actual_fs(False);ui(helpfs,False);unchanged(state);css()
            helpfs.tap();actual_fs(True);ui(helpfs,True);unchanged(state);css()
            keys.escape();actual_fs(False);unchanged(state);css()
            if not dialog.is_visible():open_help()
            ui(helpfs,False)
        close_help();unchanged(state)
        # A real browser viewport resize must update native CSS->canvas coordinates
        # while keeping the same game state and hero command.
        resize=[max(360,w-80),max(700,h-50)]
        p.set_viewport_size({"width":resize[0],"height":resize[1]});p.wait_for_timeout(260);resized_css=css();unchanged(state)
        p.get_by_test_id("recenter-hero").tap();p.wait_for_timeout(150);s=snap();box=c.bounding_box()
        q.tap();expect(banner).to_contain_text("贯风箭");px=box["x"]+box["width"]/2+s["player"]["position"]["x"]-s["camera"]["x"]+70;py=box["y"]+box["height"]/2+s["player"]["position"]["y"]-s["camera"]["y"]-55
        assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[px,py])
        before=snap();p.touchscreen.tap(px,py);p.wait_for_timeout(140);after=snap();assert abs(before["player"]["mana"]-after["player"]["mana"]-55)<1e-7 and before["tick"]==after["tick"];expect(banner).to_have_count(0)
        a.tap();map_tap(2000,900);assert snap()["order"]["type"]=="attackMove"
        move.tap();map_tap(1900,920);assert snap()["order"]["type"]=="move"
        native_lock=False;fs_events=0;relay_clicks=0
        if not baseline:
            # Explicit fullscreen and pointer lock are different native permissions.
            # Real XTest relative motion + left release exercises the existing
            # game cursor relay (no DOM mousemove/click is synthesized by this test).
            p.evaluate("""window.r68relay=[];for(const n of ['mousedown','mouseup','click'])window.addEventListener(n,e=>window.r68relay.push({n,trusted:e.isTrusted,locked:!!document.pointerLockElement,target:e.target?.closest?.('[data-testid]')?.dataset?.testid??'',active:navigator.userActivation.isActive}),true)""")
            def lock():
                p.get_by_test_id("pointer-lock-toggle").click();p.wait_for_function("document.pointerLockElement!==null&&window.__TRILANE_TEST__.snapshot()?.pointerLocked")
            def locked_click(loc):
                assert p.evaluate("document.pointerLockElement!==null")
                loc.scroll_into_view_if_needed();p.wait_for_timeout(120);box=loc.bounding_box();assert box
                base=c.bounding_box();tx=box["x"]+box["width"]/2-base["x"];ty=box["y"]+box["height"]/2-base["y"]
                for _ in range(24):
                    cur=snap()["cursor"];assert cur
                    dx=tx-cur["x"];dy=ty-cur["y"]
                    if abs(dx)<3 and abs(dy)<3:break
                    keys.move(round(max(-180,min(180,dx))),round(max(-180,min(180,dy))));p.wait_for_timeout(90)
                cur=snap()["cursor"];assert abs(cur["x"]-tx)<4 and abs(cur["y"]-ty)<4,(cur,tx,ty)
                assert loc.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])?.closest('button')===e",[base["x"]+cur["x"],base["y"]+cur["y"]])
                keys.left(True);p.wait_for_timeout(50);keys.left(False);p.wait_for_timeout(160)
            def close_any_help():
                if dialog.is_visible():
                    if p.evaluate("document.pointerLockElement!==null"):locked_click(back)
                    else:back.tap()
                    expect(dialog).to_have_count(0)
            open_help();helpfs.tap();actual_fs(True);ui(helpfs,True);close_help();state=snap();css()
            lock();locked_click(help_btn);expect(dialog).to_be_visible();ui(helpfs,True)
            locked_click(helpfs);actual_fs(False);ui(helpfs,False);unchanged(state)
            if not p.evaluate("document.pointerLockElement!==null"):
                close_any_help();lock();locked_click(help_btn);expect(dialog).to_be_visible()
            locked_click(helpfs);actual_fs(True);ui(helpfs,True);unchanged(state);close_any_help()
            relay=p.evaluate("window.r68relay")
            relay_clicks=sum(e["n"]=="click" and e["target"]=="fullscreen-help" and not e["trusted"] and e["locked"] for e in relay)
            assert relay_clicks>=2 and sum(e["n"]=="mouseup" and e["trusted"] and e["locked"] for e in relay)>=2,relay
            if not p.evaluate("document.pointerLockElement!==null"):lock()
            keys.escape();p.wait_for_function("document.pointerLockElement===null&&!window.__TRILANE_TEST__.snapshot()?.pointerLocked",timeout=7000)
            if p.evaluate("document.fullscreenElement!==null"):keys.escape()
            actual_fs(False);unchanged(state);assert p.evaluate("document.pointerLockElement===null");native_lock=True
            close_any_help();open_help();ui(helpfs,False);helpfs.tap();actual_fs(True);close_help()
            # Fullscreen never stops active simulation or changes default speed.
            pause.tap();expect(pause).to_contain_text("暂停");state=snap();open_help();p.wait_for_timeout(850);live=snap()
            assert live["tick"]>state["tick"] and live["timeScale"]==.5 and live["status"]=="playing"
            close_help();pause.tap();expect(pause).to_contain_text("继续")
            # The existing confirmed return/selection path keeps document fullscreen
            # in the same session, and explicit exit there still works.
            open_help();p.get_by_test_id("match-exit-request").tap();p.get_by_test_id("match-exit-confirm").tap()
            expect(start).to_be_visible();actual_fs(True);ui(menu,True);assert p.evaluate("window.__TRILANE_TEST__.snapshot()===null&&document.pointerLockElement===null")
            expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true" if smooth else "false")
            menu.tap();actual_fs(False);ui(menu,False)
            ev=p.evaluate("window.r68events");fs_events=sum(x["n"]=="fullscreenchange" for x in ev)
            assert fs_events>=8 and any(x["n"]=="pointerdown" and x["pointer"]=="touch" and x["target"]=="fullscreen-menu" for x in ev),ev
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"smooth":smooth,"nativeFullscreenSupported":True,"actualNativeEvents":fs_events,"initialCanvasCss":initial_css,"resizedCanvasCss":resized_css,"actualQCost":55,"movementAndCameraCoordinatesPreserved":True,"nativeEscapeAndLock":native_lock,"actualLockedRelayClicks":relay_clicks,"actualUserMenuHelp":not baseline,"liveSpeedAndSessionPreserved":not baseline,"pageErrors":errors}),flush=True)
    finally:ctx.close()

def fallback(b,url):
    # A real permissions-policy denied frame, not a spoofed implementation.
    ctx=b.new_context(viewport={"width":1024,"height":768},has_touch=True);p=ctx.new_page()
    try:
        p.set_content('<iframe allow="fullscreen \'none\'" src="'+url+'" style="width:980px;height:720px;border:0"></iframe>')
        frame=p.frame_locator("iframe");btn=frame.get_by_test_id("fullscreen-menu");status=frame.get_by_test_id("fullscreen-status-menu")
        expect(btn).to_be_disabled();expect(status).to_contain_text("不支持");assert btn.evaluate("e=>!e.ownerDocument.fullscreenEnabled")
        expect(frame.get_by_test_id("start-game")).to_be_enabled()
    finally:ctx.close()
    # Intentional negative test: untrusted programmatic click has no user
    # activation, so the *real browser* rejects requestFullscreen; this is
    # not evidence of a successful user gesture.
    ctx=b.new_context(viewport={"width":1368,"height":912});p=ctx.new_page()
    try:
        p.goto(url,wait_until="networkidle");btn=p.get_by_test_id("fullscreen-menu");expect(btn).to_be_enabled()
        # No polling during activation expiry; Playwright evaluation polling
        # itself can refresh Chromium activation, as our prior diagnostic showed.
        p.evaluate("setTimeout(()=>{window.r68NoActivation=!navigator.userActivation.isActive;document.querySelector('[data-testid=fullscreen-menu]').click()},6500)")
        p.wait_for_timeout(8500);expect(p.get_by_test_id("fullscreen-status-menu")).to_contain_text("未能");assert p.evaluate("window.r68NoActivation&&document.fullscreenElement===null")
        # A *different* genuine trusted control has native activation. Its
        # arbitrary programmatic fullscreen click must not borrow that grant.
        p.evaluate("""document.querySelector('[data-testid=display-quality-menu]').addEventListener('click',e=>{window.r68Borrowed=e.isTrusted&&navigator.userActivation.isActive;document.querySelector('[data-testid=fullscreen-menu]').click()},{once:true})""")
        p.get_by_test_id("display-quality-menu").click();expect(p.get_by_test_id("fullscreen-status-menu")).to_contain_text("未能")
        assert p.evaluate("window.r68Borrowed&&document.fullscreenElement===null")
        btn.click();p.wait_for_function("document.fullscreenElement===document.documentElement");expect(btn).to_have_attribute("aria-pressed","true");btn.click();p.wait_for_function("document.fullscreenElement===null")
        print(json.dumps({"actualPermissionsPolicyDenied":True,"noActivationUntrustedRejectionVisible":True,"borrowedActivationUntrustedRejectionVisible":True,"genuineRetryRestores":True}),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    keys=NativeKeys()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,keys,a.url,w,h,a.baseline,a.smooth)
                if not a.baseline and not a.smooth:fallback(b,a.url)
            finally:b.close()
    finally:keys.close()

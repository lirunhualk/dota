"""Real resize edge pressure: true touch, mouse and X11 locked pointer."""
import argparse,ctypes,json,math,traceback
from playwright.sync_api import sync_playwright,expect

SIZES=[(1024,768),(390,844),(320,720)]
MODES=["touch","mouse","locked"]

class NativeMouse:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XFlush.argtypes=[ctypes.c_void_p];self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def move(self,x,y):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,x,y,0);self.x11.XFlush(self.d)
    def close(self):self.x11.XCloseDisplay(self.d)

def scenario(browser,mouse,url,size,smooth,baseline,mode,headless):
    w,h=size
    ctx=browser.new_context(viewport={"width":1368,"height":912},has_touch=mode=="touch",device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def events():return p.evaluate("window.r89Inputs")
    def reset():p.evaluate("window.r89Inputs=[]")
    def same_native(a,b):
        assert all(a[k]==b[k] for k in ["tick","player","order","timeScale"]),[k for k in ["tick","player","order","timeScale"] if a[k]!=b[k]]
        assert a["timeScale"]==.5
    def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
    def clamped(pos,ww,hh):return {"x":max(ww/2,min(3200-ww/2,pos["x"])),"y":max(hh/2,min(2200-hh/2,pos["y"]))}
    def real_relative(x,y):
        # Actual X11 relative movement; adapt to observed DPR/acceleration.
        for _ in range(16):
            c=snap()["cursor"];assert c
            dx=x-c["x"];dy=y-c["y"]
            if abs(dx)<=2 and abs(dy)<=2:break
            mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(85)
        c=snap()["cursor"];assert abs(c["x"]-x)<=3 and abs(c["y"]-y)<=3,(c,x,y)
    def neutral_mouse(ww,hh):
        x=round(ww*.45);y=round(hh*.45)
        assert p.get_by_test_id("battle-canvas").evaluate("(e,a)=>document.elementFromPoint(a[0],a[1])===e",[x,y])
        p.mouse.move(x-5,y-7);p.mouse.move(x,y);p.wait_for_timeout(130)
        return x,y
    try:
        print(json.dumps({"R89_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"headless":headless}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        click=lambda e:e.tap() if mode=="touch" else e.click()
        if smooth:
            click(p.get_by_test_id("display-quality-menu"));expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        click(p.get_by_test_id("hero-ranger"));click(p.get_by_test_id("start-game"))
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");pause=p.get_by_test_id("pause-toggle")
        if mode=="touch":
            assert p.evaluate("document.pointerLockElement===null")
            click(mm);click(pause);expect(pause).to_contain_text("继续")
            # The actual touch pause control creates the physical compatibility
            # cursor on the old 1368-wide HUD, as in the original R88 failure.
        else:
            p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            p.keyboard.press("p");expect(pause).to_contain_text("继续")
            p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
            mm.click()
            if mode=="locked":
                p.get_by_test_id("pointer-lock-toggle").click()
                p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
                real_relative(1014,410)
            else:
                p.mouse.move(1004,402);p.mouse.move(1014,410)
        p.wait_for_timeout(180)
        assert canvas.evaluate("(e,s)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*s))<=1",1.35 if smooth else 1)
        p.evaluate("""window.r89Inputs=[];for(const n of ['mousemove','mousedown','mouseup','touchstart','touchend','pointerlockchange','resize'])window.addEventListener(n,e=>{window.r89Inputs.push({n,trusted:e.isTrusted,dx:e.movementX??null,dy:e.movementY??null,x:e.clientX??null,y:e.clientY??null,locked:!!document.pointerLockElement})},true)""")
        before=snap();assert before["cursor"] and 1000<=before["cursor"]["x"]<=1023,(mode,before["cursor"])
        assert before["pointerLocked"]==(mode=="locked") and before["order"]=={"type":"idle"}
        assert 1400<before["camera"]["x"]<1800 and 900<before["camera"]["y"]<1300,before["camera"]
        p.wait_for_timeout(180);assert dist(before["camera"],snap()["camera"])<2,(before["camera"],snap()["camera"])
        # No pointer event is injected or sent after this CSS viewport change.
        reset();p.set_viewport_size({"width":w,"height":h})
        p.wait_for_function("([w,h])=>{const r=document.querySelector('[data-testid=battle-canvas]').getBoundingClientRect();return Math.abs(r.width-w)<=1&&Math.abs(r.height-h)<=1}",arg=[w,h])
        p.wait_for_timeout(350)
        after=snap();observed=events();drift=after["camera"]["x"]-before["camera"]["x"]
        raw=after["cursor"]
        edge_hit=bool(raw and canvas.evaluate("(e,p)=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+Math.max(0,Math.min(r.width-1,p.x)),r.y+Math.max(0,Math.min(r.height-1,p.y)))===e}",raw))
        print(json.dumps({"R89_RESIZE_ONLY":True,"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"oldCursor":before["cursor"],"newCursor":after["cursor"],"oldCamera":before["camera"],"newCamera":after["camera"],"drift":drift,"headless":headless,"edgeHit":edge_hit,"events":observed},ensure_ascii=False),flush=True)
        same_native(before,after);assert after["pointerLocked"]==before["pointerLocked"]
        if mode=="locked":
            assert after["cursor"] and abs(after["cursor"]["x"]-min(w-1,before["cursor"]["x"]))<2,(before["cursor"],after["cursor"])
        elif not baseline and before["cursor"]["x"]>=w:assert after["cursor"] is None,after["cursor"]
        assert not any(e["n"]=="mousemove" and e["trusted"] and (e["dx"] or e["dy"]) for e in observed),observed
        assert abs(after["camera"]["y"]-before["camera"]["y"])<2
        if baseline:
            # Exact headed reproduction has 10 positive and eight actual
            # browser-cleared-cursor negatives. Headless is a separately
            # reported observation: retained actual edge cursor vs clear.
            if headless:
                if raw and edge_hit:assert drift>25,(mode,w,drift,raw,observed)
                else:assert dist(after["camera"],before["camera"])<2,(mode,w,drift,raw,observed)
            elif w==1024 or mode=="locked":assert drift>25,(mode,w,drift,observed)
            else:assert raw is None and dist(after["camera"],before["camera"])<2,(mode,w,drift,raw,observed)
        else:
            assert dist(after["camera"],before["camera"])<2,(mode,w,drift,observed)
            # Keyboard navigation remains independent of stale pointer pressure,
            # before any real mouse event re-arms edge scrolling.
            canvas.focus();p.keyboard.down("ArrowLeft");p.wait_for_timeout(230);p.keyboard.up("ArrowLeft")
            moved=snap();assert moved["camera"]["x"]<after["camera"]["x"]-35,(after["camera"],moved["camera"])
            same_native(before,moved)
            p.wait_for_timeout(120);assert dist(moved["camera"],snap()["camera"])<2
            if mode=="mouse" and w==1024:
                # The actual physical pointer is still in the new right-edge
                # zone. A fresh native left click (no mouse movement) restores
                # the original edge gesture without issuing a hero order.
                reset();preclick=snap();p.mouse.down();p.mouse.up();p.wait_for_timeout(230);postclick=snap()
                assert postclick["camera"]["x"]>preclick["camera"]["x"]+35,(preclick["camera"],postclick["camera"])
                assert any(e["n"]=="mousedown" and e["trusted"] for e in events()),events()
                assert not any(e["n"]=="mousemove" and e["trusted"] and (e["dx"] or e["dy"]) for e in events()),events()
                same_native(before,postclick)
        # Legitimate physical edge movement must work normally without a resize
        # after the deliberate neutral reposition; locked movement uses XTest.
        reset()
        if mode=="locked":real_relative(round(w*.45),round(h*.45))
        else:neutral_mouse(w,h)
        neutral=snap();p.wait_for_timeout(140);assert dist(neutral["camera"],snap()["camera"])<2
        reset()
        if mode=="locked":real_relative(w-2,round(h*.45))
        else:p.mouse.move(w-2,round(h*.45))
        p.wait_for_timeout(310);edge=snap()
        edge_delta=edge["camera"]["x"]-neutral["camera"]["x"]
        assert edge_delta>35,(mode,w,neutral["camera"],edge["camera"])
        assert any(e["n"]=="mousemove" and e["trusted"] and (e["dx"] or e["dy"]) for e in events()),events()
        same_native(before,edge)
        if mode=="locked":
            assert edge["pointerLocked"] and abs(edge["cursor"]["x"]-(w-2))<=3
            real_relative(round(w*.45),round(h*.45))
            p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        x,y=neutral_mouse(w,h)
        # Actual unlocked middle drag and Space recenter after resize.
        canvas.focus();middle=snap()
        p.mouse.down(button="middle");p.mouse.move(x+35,y+15,steps=3);p.wait_for_timeout(120)
        drag=snap();p.mouse.up(button="middle")
        assert dist(drag["camera"],clamped({"x":middle["camera"]["x"]-35,"y":middle["camera"]["y"]-15},w,h))<2,(middle["camera"],drag["camera"])
        same_native(before,drag)
        p.keyboard.press("Space");p.wait_for_timeout(160);center=snap()
        assert dist(center["camera"],clamped(center["player"]["position"],w,h))<2,(center["camera"],center["player"]["position"])
        same_native(before,center);assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"headless":headless,"oldCursor":before["cursor"],"resizedCursor":after["cursor"],"resizeDriftX":drift,"noTrustedMovement":True,"realEdgeTravel":edge_delta,"middleAndSpace":True,"nativeUnchanged":True,"pageErrors":errors}
    finally:ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");p.add_argument("--mode",choices=MODES);p.add_argument("--headless",action="store_true");p.add_argument("--headed-missing-only",action="store_true");a=p.parse_args()
    assert not (a.headless and a.mode=="locked")
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=a.headless,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
            failures=[]
            try:
                for size in SIZES:
                    for mode in ([a.mode] if a.mode else (MODES[:2] if a.headless else MODES)):
                        if a.headed_missing_only and (size[0]==1024 or mode=="locked"):continue
                        try:print(json.dumps(scenario(b,mouse,a.url,size,a.smooth,a.baseline,mode,a.headless),ensure_ascii=False),flush=True)
                        except Exception as e:traceback.print_exc();failures.append([size,mode,str(e)])
                assert not failures,failures
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

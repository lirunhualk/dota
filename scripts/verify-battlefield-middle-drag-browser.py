"""Real middle-button map grab, native X11 relative input under pointer lock."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect

class NativeMouse:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XFlush.argtypes=[ctypes.c_void_p];self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d,"headed X display unavailable"
    def move(self,x,y):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,x,y,0);self.x11.XFlush(self.d)
    def button(self,down):
        assert self.xtest.XTestFakeButtonEvent(self.d,2,int(down),0);self.x11.XFlush(self.d)
    def close(self):
        self.button(False);self.x11.XCloseDisplay(self.d)

def scenario(browser,mouse,url,w,h,baseline,smooth=False):
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1);page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
    def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
    def clamp(x,y):return {"x":max(w/2,min(3200-w/2,x)),"y":max(h/2,min(2200-h/2,y))}
    try:
        page.goto(url,wait_until="networkidle");
        if smooth:page.get_by_test_id("display-quality-menu").click();expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click();page.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续");page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas");
        if smooth:assert canvas.evaluate("e=>e.width===Math.round(e.getBoundingClientRect().width*1.35) && window.devicePixelRatio===2")
        mm=page.get_by_test_id("minimap");banner=page.get_by_test_id("targeting-status")
        def center_pointer():
            x,y=round(w*.45),round(h*.43);page.mouse.move(w*.40,h*.41);page.mouse.move(x,y);page.wait_for_timeout(120)
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y]);return x,y
        def mapclick(x,y,button="left"):
            b=mm.bounding_box();xy=(b["x"]+b["width"]*x/3200,b["y"]+b["height"]*y/2200)
            page.mouse.click(*xy,button=button);page.wait_for_timeout(160)
        def no_drift(camera):
            page.wait_for_timeout(160);assert dist(snap()["camera"],camera)<2,(snap()["camera"],camera)
        def unchanged(before):
            s=snap();assert before["player"]==s["player"] and before["order"]==s["order"] and before["tick"]==s["tick"] and before["timeScale"]==s["timeScale"]==.5
        def drag_start_unlocked():
            x,y=center_pointer();page.mouse.down(button="middle");page.wait_for_timeout(60);return x,y
        def observed():
            return page.evaluate("window.midInputs")
        def reset_inputs():
            page.evaluate("window.midInputs=[]")
        page.evaluate("""window.midInputs=[];for(const n of ['mousedown','mouseup','mousemove','auxclick'])window.addEventListener(n,e=>{if(e.isTrusted)window.midInputs.push({n,button:e.button,buttons:e.buttons,x:e.clientX,y:e.clientY,dx:e.movementX,dy:e.movementY,locked:!!document.pointerLockElement});},true)""")
        mapclick(1900,1100,"right");assert snap()["order"]["type"]=="move";mapclick(1600,1100);center_pointer();canvas.focus();page.keyboard.press("q");expect(banner).to_contain_text("贯风箭")
        # Actual ordinary middle hold in unlocked mode, with non-edge start
        # and end. Native trusted deltas cannot be mistaken for edge scrolling.
        before=snap();reset_inputs();x,y=drag_start_unlocked();page.mouse.move(x+70,y+38,steps=4);page.wait_for_timeout(160);after=snap()
        moves=[e for e in observed() if e["n"]=="mousemove" and e["buttons"]&4];assert moves and all(not e["locked"] for e in moves)
        assert any(e["n"]=="mousedown" and e["button"]==1 for e in observed());assert moves[-1]["x"]-x==70 and moves[-1]["y"]-y==38,moves
        if baseline:assert dist(before["camera"],after["camera"])<2
        else:assert dist(after["camera"],clamp(before["camera"]["x"]-70,before["camera"]["y"]-38))<2,(before,after,moves)
        unchanged(before);expect(banner).to_contain_text("贯风箭")
        page.mouse.up(button="middle");released=snap()["camera"];page.mouse.move(x+52,y+25);no_drift(released);unchanged(before)
        if not baseline:
            # Real camera clamp on the edge, not a changed hero destination.
            mapclick(w/2+35,1100);x,y=drag_start_unlocked();page.mouse.move(x+70,y);page.wait_for_timeout(120);assert abs(snap()["camera"]["x"]-w/2)<2
            page.mouse.up(button="middle");unchanged(before)
            # Native Space cancels map grab and recenters while the actual
            # middle button is still held, so later mouse motion cannot pan.
            mapclick(1600,1100);x,y=drag_start_unlocked();page.mouse.move(x+30,y+18);page.keyboard.press("Space");page.wait_for_timeout(140);hero=snap();assert dist(hero["camera"],clamp(hero["player"]["position"]["x"],hero["player"]["position"]["y"]))<2
            page.mouse.move(x+55,y+25);no_drift(hero["camera"]);page.mouse.up(button="middle");expect(banner).to_contain_text("贯风箭")
            # Real Escape cancels both unlocked camera grab and pending Q;
            # never turn its eventual middle release into a gameplay click.
            mapclick(1600,1100);x,y=drag_start_unlocked();page.mouse.move(x+35,y+20);page.wait_for_timeout(120);esc=snap()["camera"];page.keyboard.press("Escape");expect(banner).to_have_count(0);page.mouse.move(x+65,y+25);no_drift(esc);page.mouse.up(button="middle");unchanged(before)
            canvas.focus();page.keyboard.press("q");expect(banner).to_contain_text("贯风箭")
        # Actual pointer lock. Native XTest generates trusted X11 relative
        # events; no DOM-synthetic motion, forced virtual state or CSS cursor.
        mapclick(1600,1100);page.get_by_test_id("pointer-lock-toggle").click();page.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas.focus();page.keyboard.press("q");expect(banner).to_contain_text("贯风箭")
        s=snap();assert abs(s["cursor"]["x"]-w/2)<3 and abs(s["cursor"]["y"]-h/2)<3,s["cursor"]
        reset_inputs();mouse.button(True);page.wait_for_timeout(80);mouse.move(40,22);page.wait_for_timeout(90);mouse.move(35,16);page.wait_for_timeout(160);locked=snap()
        inputs=observed();assert any(e["n"]=="mousedown" and e["button"]==1 and e["locked"] for e in inputs),inputs
        rel=[e for e in inputs if e["n"]=="mousemove" and e["buttons"]&4 and e["locked"]]
        dx=sum(e["dx"] for e in rel);dy=sum(e["dy"] for e in rel)
        assert dx>=45 and dy>=18,(dx,dy,rel,"actual relative input calibration")
        if baseline:assert dist(s["camera"],locked["camera"])<2,(s,locked,rel)
        else:assert dist(locked["camera"],clamp(s["camera"]["x"]-dx,s["camera"]["y"]-dy))<2,(s,locked,rel)
        unchanged(s);expect(banner).to_contain_text("贯风箭");mouse.button(False);page.wait_for_timeout(120);released=snap()["camera"];mouse.move(-12,-6);no_drift(released)
        # Escape is native lock release. Candidate also cancels a genuine
        # still-held middle grab immediately when the native lock disappears.
        if not baseline:
            before_esc_grab=snap()["camera"];mouse.button(True);page.wait_for_timeout(60);mouse.move(25,12);page.wait_for_timeout(140);esc_locked=snap()["camera"];assert dist(before_esc_grab,esc_locked)>20
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
            mouse.move(20,10);page.wait_for_timeout(120);no_drift(esc_locked);mouse.button(False)
        else:
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        center_pointer();mapclick(1600,1100);edge_start=snap()["camera"];page.mouse.move(w-2,h*.45);page.wait_for_timeout(320);edge=snap()["camera"];assert edge["x"]>edge_start["x"]+30,(edge_start,edge);center_pointer();unchanged(s)
        if not baseline:
            # Native tab switch while middle held, without simulated blur.
            ctx.new_cdp_session(page).send("Emulation.setFocusEmulationEnabled",{"enabled":False});page.bring_to_front();page.wait_for_function("document.hasFocus()",polling=100,timeout=4000)
            # The independent native X11 diagnosis showed that after a real
            # tab switch XTest moves the root pointer but neither page receives
            # motion. In unlocked mode use Playwright's real mouse button/move
            # input, retaining the trusted middle-held mask across focus.
            mapclick(1600,1100);x,y=center_pointer();before_blur_grab=snap()["camera"];page.mouse.down(button="middle");page.mouse.move(x+40,y+20,steps=2);page.wait_for_timeout(120);blur_before=snap()["camera"];assert dist(before_blur_grab,blur_before)>30
            page.evaluate("window.realMiddleBlur=false;window.addEventListener('blur',()=>window.realMiddleBlur=true,{once:true})")
            other=ctx.new_page();ctx.new_cdp_session(other).send("Emulation.setFocusEmulationEnabled",{"enabled":False});other.bring_to_front();other.wait_for_function("document.hasFocus()",polling=100,timeout=4000)
            page.wait_for_function("(window.realMiddleBlur||document.visibilityState==='hidden')&&!document.hasFocus()",polling=100,timeout=4000)
            page.bring_to_front();page.wait_for_function("document.hasFocus()",polling=100,timeout=4000);reset_inputs();page.mouse.move(x+65,y+30,steps=2);no_drift(blur_before)
            resumed=[e for e in observed() if e["n"]=="mousemove" and (e["dx"]!=0 or e["dy"]!=0)];assert any(e["buttons"]&4 for e in resumed),"real middle-held motion after blur missing"
            page.mouse.up(button="middle");other.close();no_drift(blur_before);unchanged(before)
        assert not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"unlockedTrustedDelta":[70,38],"lockedTrustedDelta":[dx,dy],"unlockedActualCameraTravel":dist(before["camera"],after["camera"]),"lockedActualCameraTravel":dist(s["camera"],locked["camera"]),"releaseStops":True,"edgePreserved":True,"nativeOrderAndAimPreservedDuringDrag":True,"realBlurCancels":not baseline,"pageErrors":errors}
    finally:
        mouse.button(False);ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for w,h in [(1368,912),(1024,768),(390,844)]:print(json.dumps(scenario(b,mouse,a.url,w,h,a.baseline,a.smooth),ensure_ascii=False),flush=True)
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

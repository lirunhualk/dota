"""Real top HUD right-click pending aim cancellation; exact parent and candidate."""
import argparse,ctypes,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
AIMS=[("q","ability-Q","贯风箭"),("a","attack-move-toggle","攻击移动 A"),("m","move-target-toggle","强制移动 M")]
class NativeMouse:
    def __init__(self):
        self.x11=ctypes.CDLL("libX11.so.6");self.xtest=ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes=[ctypes.c_char_p];self.x11.XOpenDisplay.restype=ctypes.c_void_p
        self.x11.XFlush.argtypes=[ctypes.c_void_p];self.x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
        self.xtest.XTestFakeRelativeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        self.xtest.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        self.d=self.x11.XOpenDisplay(None);assert self.d
    def relative(self,x,y):
        assert self.xtest.XTestFakeRelativeMotionEvent(self.d,x,y,0);self.x11.XFlush(self.d)
    def click(self,button):
        b=3 if button=="right" else 1
        assert self.xtest.XTestFakeButtonEvent(self.d,b,1,0);self.x11.XFlush(self.d)
        assert self.xtest.XTestFakeButtonEvent(self.d,b,0,0);self.x11.XFlush(self.d)
    def close(self):self.x11.XCloseDisplay(self.d)

def scenario(browser,mouse,url,w,h,smooth,baseline,locked):
    p=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1)
    errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    p.goto(url,wait_until="networkidle",timeout=20000)
    if smooth:p.get_by_test_id("display-quality-menu").click()
    p.get_by_test_id("hero-ranger").click();p.get_by_test_id("start-game").click()
    p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot()?.pointerLocked")
    p.keyboard.press("p");expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
    if not locked:
        p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
    canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");banner=p.get_by_test_id("targeting-status")
    hud=p.locator(".hero-status .status-bar.mana");control=p.get_by_test_id("ability-W")
    top=[(name,p.get_by_test_id(name)) for name in ("scoreboard-toggle","pause-toggle","speed-toggle","recenter-hero","pointer-lock-toggle")]+[("help",p.get_by_role("button",name="打开操作说明")),("passiveScore",p.locator(".team-score.verdant"))]
    bottom=[("passiveMana",hud),("abilityW",control)]
    def no_side_effects():
        assert p.get_by_test_id("scoreboard-dialog").count()==0 and p.get_by_test_id("shop-dialog").count()==0 and p.get_by_role("dialog",name="战场操作").count()==0
        expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def same(a,z):
        assert all(a[k]==z[k] for k in ("tick","player","order","timeScale","camera","pointerLocked")),[k for k in ("tick","player","order","timeScale","camera","pointerLocked") if a[k]!=z[k]]
        assert a["timeScale"]==.5 and a["pointerLocked"]==locked
    def center(loc):
        r=loc.bounding_box();assert r
        return round(r["x"]+r["width"]/2),round(r["y"]+r["height"]/2)
    def point(x,y):
        if locked:
            for _ in range(18):
                q=snap()["cursor"];assert q
                dx=x-q["x"];dy=y-q["y"]
                if abs(dx)<=2 and abs(dy)<=2:break
                mouse.relative(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))))
                p.wait_for_timeout(70)
            q=snap()["cursor"];assert abs(q["x"]-x)<=3 and abs(q["y"]-y)<=3,(q,x,y)
            return q["x"],q["y"]
        p.mouse.move(x,y);p.wait_for_timeout(100);return x,y
    def real_hit(loc,pos):return loc.evaluate("(e,p)=>e.contains(document.elementFromPoint(...p))",pos)
    def click_at(pos,button):
        if locked:mouse.click(button)
        else:p.mouse.click(*pos,button=button)
        p.wait_for_timeout(150)
    def target_point(loc):
        q=point(*center(loc));assert real_hit(loc,q),(q,loc.bounding_box())
        return q
    def click_control(loc):
        q=target_point(loc);click_at(q,"left")
    def arm(key,id,label):
        canvas.focus();p.keyboard.press(key);expect(banner).to_contain_text(label);expect(p.get_by_test_id(id)).to_have_attribute("aria-pressed","true")
    def record_right(loc,pos):
        assert real_hit(loc,pos)
        before=snap();p.evaluate("window.r126Events=[]")
        click_at(pos,"right");after=snap();same(before,after)
        events=p.evaluate("window.r126Events")
        assert any(e["type"]=="mousedown" and e["trusted"] and e["button"]==2 and e["locked"]==locked for e in events),events
        return {"events":events,"stateUnchanged":True,"cursor":pos}
    def dismiss_native_menu():
        # Existing unlocked contextmenu behavior is intentionally left
        # alone. A real Escape dismisses any native browser menu.
        if not locked:p.keyboard.press("Escape");p.wait_for_timeout(100)
    def reset_aim(btn):
        if not locked:dismiss_native_menu()
        if banner.count():click_control(btn)
        expect(banner).to_have_count(0)
    def canvas_point():
        q=canvas.evaluate("""e=>{const b=e.getBoundingClientRect();for(const a of [[.60,.42],[.55,.42],[.45,.44]]){const x=b.x+b.width*a[0],y=b.y+b.height*a[1];if(document.elementFromPoint(x,y)===e)return [x,y]}throw Error("no battlefield")}""")
        pos=point(*q);assert real_hit(canvas,pos)
        return pos
    try:
        canvas.focus();p.keyboard.press("h");p.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='hold'")
        initial=snap();assert initial["order"]=={"type":"hold"} and initial["pointerLocked"]==locked
        p.evaluate("""window.r126Events=[];for(const type of ["mousedown","mouseup","contextmenu"])window.addEventListener(type,e=>{const a={type,trusted:e.isTrusted,button:e.button,locked:!!document.pointerLockElement,target:e.target?.closest?.('[data-testid]')?.dataset?.testid||e.target?.className||'',defaultPrevented:e.defaultPrevented};window.r126Events.push(a);setTimeout(()=>a.defaultPrevented=e.defaultPrevented,0)},true)""")
        rows=[]
        for key,id,label in AIMS:
            btn=p.get_by_test_id(id)
            if not locked:
                arm(key,id,label);before=snap();p.keyboard.press("Escape");expect(banner).to_have_count(0);same(before,snap())
            # Parent's two authoritative right-click cancellation paths remain exact.
            arm(key,id,label);pos=canvas_point();can=record_right(canvas,pos);expect(banner).to_have_count(0)
            arm(key,id,label);pos=target_point(mm);mini=record_right(mm,pos);expect(banner).to_have_count(0)
            for name,loc in top+bottom:
                arm(key,id,label);pos=target_point(loc);rec=record_right(loc,pos)
                no_side_effects()
                if baseline and (name,loc) in top:
                    expect(banner).to_contain_text(label);expect(btn).to_have_attribute("aria-pressed","true")
                else:
                    expect(banner).to_have_count(0);expect(btn).to_have_attribute("aria-pressed","false")
                rec.update({"key":key,"target":name,"pendingRetained":baseline and (name,loc) in top,"canvasControl":can["stateUnchanged"],"minimapControl":mini["stateUnchanged"]})
                rows.append(rec);reset_aim(btn)
            assert snap()["player"]==initial["player"] and snap()["order"]==initial["order"] and snap()["tick"]==initial["tick"]
        # With no pending aim, ordinary HUD right-click remains harmless.
        no_aim=[]
        for name,loc in top+bottom:
            pos=target_point(loc);rec=record_right(loc,pos);expect(banner).to_have_count(0);rec["target"]=name;no_aim.append(rec);no_side_effects();dismiss_native_menu()
        # Modal remains authoritative; right-click its actual hit and do not
        # dispatch through to the battlefield or change native order/resources.
        canvas.focus();p.keyboard.press("t");dialog=p.get_by_test_id("scoreboard-dialog");expect(dialog).to_be_visible()
        pos=target_point(dialog);modal=record_right(dialog,pos);expect(dialog).to_be_visible()
        if not locked:dismiss_native_menu()
        if dialog.count():p.keyboard.press("t")
        expect(dialog).to_have_count(0)
        # Real ordinary right-click on battlefield with no pending aim still
        # commits a move, rather than becoming a global cancellation handler.
        pos=canvas_point();before=snap();p.evaluate("window.r126Events=[]");click_at(pos,"right")
        after=snap();assert after["order"]["type"]=="move",after["order"]
        expected=[max(24,min(3176,before["camera"]["x"]+pos[0]-w/2)),max(24,min(2176,before["camera"]["y"]+pos[1]-h/2))]
        assert math.hypot(after["order"]["destination"]["x"]-expected[0],after["order"]["destination"]["y"]-expected[1])<=3
        assert after["player"]==before["player"] and after["tick"]==before["tick"] and after["timeScale"]==.5
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"locked":locked,"rows":rows,"noAim":no_aim,"modal":modal,"actualMove":after["order"],"pageErrors":errors}
    finally:p.close()

def main():
    a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");a=a.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
            try:
                for w,h in SIZES:
                    for locked in (False,True):print("R126_RESULT "+json.dumps(scenario(b,mouse,a.url,w,h,a.smooth,a.baseline,locked),ensure_ascii=False),flush=True)
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

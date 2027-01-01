"""Real native success/rejection toast must never consume battlefield input."""
import argparse,ctypes,json,math,traceback
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844)]
MODES=["mouse","touch","locked"]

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

def scenario(browser,mouse,url,size,smooth,baseline,mode):
    w,h=size;touch=mode=="touch";locked=mode=="locked"
    ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=touch,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def same_actor(a,b):
        assert all(a[k]==b[k] for k in ["tick","player","timeScale","camera","pointerLocked"]),[k for k in ["tick","player","timeScale","camera","pointerLocked"] if a[k]!=b[k]]
        assert a["timeScale"]==.5
    def real_relative(x,y):
        for _ in range(18):
            c=snap()["cursor"];assert c
            dx=x-c["x"];dy=y-c["y"]
            if abs(dx)<=2 and abs(dy)<=2:break
            mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(70)
        c=snap()["cursor"];assert abs(c["x"]-x)<=3 and abs(c["y"]-y)<=3,(c,x,y)
        return (c["x"],c["y"])
    def point(x,y):
        if locked:return real_relative(x,y)
        if not touch:p.mouse.move(x,y)
        return (x,y)
    def click_xy(x,y,button="left"):
        pos=point(x,y)
        if locked:mouse.click(button)
        elif touch:
            assert button=="left";p.touchscreen.tap(x,y)
        else:p.mouse.click(x,y,button=button)
        return pos
    def control(locator):
        if touch:locator.tap()
        elif locked:
            b=locator.bounding_box();assert b;click_xy(round(b["x"]+b["width"]/2),round(b["y"]+b["height"]/2))
        else:locator.click()
    def events():return p.evaluate("window.r90Inputs")
    def reset():p.evaluate("window.r90Inputs=[]")
    def native_click_seen():
        e=events();assert any(x["trusted"] and x["n"] in ("mousedown","pointerdown","touchstart") for x in e),e
        if locked:assert any(x["trusted"] and x["locked"] and x["n"]=="mousedown" for x in e),e
    try:
        print(json.dumps({"R90_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        entry=lambda e:e.tap() if touch else e.click()
        if smooth:
            entry(p.get_by_test_id("display-quality-menu"));expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        entry(p.get_by_test_id("hero-ranger"));entry(p.get_by_test_id("start-game"))
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        canvas=p.get_by_test_id("battle-canvas");pause=p.get_by_test_id("pause-toggle");mm=p.get_by_test_id("minimap")
        toast=p.locator(".toast");banner=p.get_by_test_id("targeting-status");move=p.get_by_test_id("move-target-toggle");stop=p.get_by_test_id("stop-command")
        if touch:
            assert p.evaluate("document.pointerLockElement===null");entry(mm);entry(pause)
        else:
            p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            p.keyboard.press("p");p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
            entry(mm)
            if locked:
                p.get_by_test_id("pointer-lock-toggle").click();p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
        expect(pause).to_contain_text("继续")
        canvas.focus();p.wait_for_timeout(130)
        assert snap()["pointerLocked"]==locked and snap()["order"]=={"type":"idle"}
        assert 1400<snap()["camera"]["x"]<1800 and 900<snap()["camera"]["y"]<1300,snap()["camera"]
        assert canvas.evaluate("(e,s)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*s))<=1",1.35 if smooth else 1)
        p.evaluate("""window.r90Inputs=[];for(const n of ['mousedown','mouseup','pointerdown','touchstart','click'])window.addEventListener(n,e=>window.r90Inputs.push({n,trusted:e.isTrusted,locked:!!document.pointerLockElement,button:e.button??null,ts:performance.now(),target:e.target?.getAttribute?.('data-testid')??e.target?.className??e.target?.tagName??null}),true)""")
        def world(pos,state):return {"x":state["camera"]["x"]+pos[0]-w/2,"y":state["camera"]["y"]+pos[1]-h/2}
        def empty_ground(pos,state):
            pt=world(pos,state)
            return 80<pt["x"]<3120 and 80<pt["y"]<2120 and not any(u["alive"] and u["team"]=="ember" and math.hypot(u["position"]["x"]-pt["x"],u["position"]["y"]-pt["y"])<=u["radius"]+38 for k in ["aiTactics","towerTactics","creepTactics","coreTactics"] for u in state[k])
        def toast_point(text):
            expect(toast).to_contain_text(text);b=toast.bounding_box();assert b
            assert b["width"]>35 and b["height"]>15 and b["x"]>=0 and b["x"]+b["width"]<=w+1 and b["y"]>=0 and b["y"]+b["height"]<=h+1,b
            state=snap()
            options=[(round(b["x"]+b["width"]*xx),round(b["y"]+b["height"]*.5)) for xx in [.5,.3,.7]]
            pos=next((q for q in options if empty_ground(q,state)),None);assert pos,(state["camera"],b)
            actual=point(*pos)
            expect(toast).to_contain_text(text)
            record=p.evaluate("""([x,y])=>{const t=document.querySelector('.toast'),c=document.querySelector('[data-testid=battle-canvas]'),list=document.elementsFromPoint(x,y);return {pointerEvents:getComputedStyle(t).pointerEvents,topIsToast:list[0]===t,topIsCanvas:list[0]===c,canvasBelow:list.includes(c),text:t.textContent}}""",actual)
            assert record["canvasBelow"],(actual,b,record)
            if baseline:assert record["pointerEvents"]!="none" and record["topIsToast"],record
            else:assert record["pointerEvents"]=="none" and record["topIsCanvas"],record
            assert empty_ground(actual,snap()),actual
            return actual,record
        def assert_move(before,pos):
            after=snap();same_actor(before,after)
            assert after["order"]["type"]=="move",after["order"]
            d=after["order"]["destination"];expected=world(pos,before)
            assert math.hypot(d["x"]-expected["x"],d["y"]-expected["y"])<=3,(d,expected)
            expect(banner).to_have_count(0)
            return after["order"]
        def verify_move_to_toast(text):
            if touch:control(move);expect(banner).to_contain_text("强制移动")
            pos,record=toast_point(text);before=snap();assert before["order"]=={"type":"idle"}
            reset();actual=click_xy(*pos,button="left" if touch else "right");p.wait_for_timeout(120);native_click_seen()
            if baseline:
                same_actor(before,snap());assert snap()["order"]==before["order"]
                if touch:expect(banner).to_contain_text("强制移动")
                expect(toast).to_contain_text(text);expect(toast).to_have_count(0,timeout=3300)
                actual=click_xy(*pos,button="left" if touch else "right");p.wait_for_timeout(100)
                after=assert_move(before,actual);recovered=True
            else:
                after=assert_move(before,actual);recovered=False
                if not touch:expect(toast).to_contain_text(text)
                else:expect(toast).to_contain_text("强制移动")
            return {"hit":record,"moveWhileToast":not baseline,"samePointAfterExpiry":recovered,"actualDestination":after["destination"]}
        def verify_stop_immediate():
            control(stop)
            immediate=snap()
            try:
                assert immediate["order"]=={"type":"idle"}
            except AssertionError:
                first=events()
                p.wait_for_timeout(250)
                later=snap()
                print(json.dumps({"R90_STOP_FAILURE":{"immediate":immediate["order"],"later":later["order"],"immediateCursor":immediate["cursor"],"laterCursor":later["cursor"],"eventsAtFailure":first[-40:],"eventsLater":events()[-40:],"trueHit":p.evaluate("([x,y])=>document.elementFromPoint(x,y)?.closest('button')?.dataset?.testid",[immediate["cursor"]["x"],immediate["cursor"]["y"]]) if immediate["cursor"] else None}},ensure_ascii=False),flush=True)
                raise
        initial=snap()
        if touch:control(p.get_by_test_id("ability-R"))
        else:p.keyboard.press("r")
        expect(toast).to_contain_text("施放 猎手专注")
        spent=snap();assert spent["tick"]==initial["tick"] and abs(initial["player"]["mana"]-spent["player"]["mana"]-110)<1e-8
        assert any(s["type"]=="attack-speed" and s["remaining"]>0 for s in spent["player"]["statuses"])
        expect(p.get_by_test_id("ability-R")).to_have_attribute("data-readiness","cooldown")
        success=verify_move_to_toast("施放 猎手专注")
        verify_stop_immediate()
        def reject():
            if touch:control(p.get_by_test_id("ability-E"))
            else:p.keyboard.press("e")
            expect(banner).to_contain_text("疾影翻滚")
            q=(round(w*.52),round(h*.43));preposition=snap();q=point(*q);p.wait_for_timeout(130)
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",q)
            before=snap();print(json.dumps({"R90_E_POSITION":{"mode":mode,"viewport":[w,h],"smooth":smooth,"preCamera":preposition["camera"],"readyCamera":before["camera"],"cursor":q}},ensure_ascii=False),flush=True)
            assert all(preposition[k]==before[k] for k in ["tick","player","order","timeScale","pointerLocked"])
            assert math.hypot(world(q,before)["x"]-before["player"]["position"]["x"],world(q,before)["y"]-before["player"]["position"]["y"])>330
            click_xy(*q);expect(toast).to_contain_text("目标位置超出施法距离");expect(banner).to_contain_text("疾影翻滚")
            same_actor(before,snap());assert snap()["order"]==before["order"]
        reject()
        if touch:
            rejection=verify_move_to_toast("目标位置超出施法距离")
        else:
            pos,record=toast_point("目标位置超出施法距离");before=snap();reset()
            click_xy(*pos,button="right");p.wait_for_timeout(100);native_click_seen();same_actor(before,snap())
            assert snap()["order"]==before["order"]=={"type":"idle"}
            if baseline:
                expect(banner).to_contain_text("疾影翻滚");expect(toast).to_contain_text("目标位置超出施法距离")
                expect(toast).to_have_count(0,timeout=3300);click_xy(*pos,button="right")
            expect(banner).to_have_count(0)
            actual=click_xy(*pos,button="right");p.wait_for_timeout(100)
            after=assert_move(before,actual)
            rejection={"hit":record,"cancelWhileToast":not baseline,"samePointAfterExpiry":baseline,"actualDestination":after["destination"]}
        verify_stop_immediate()
        # A genuinely modal overlay must still own the same hit point even
        # with a real new rejection toast behind it.
        reject();pos,_=toast_point("目标位置超出施法距离")
        if touch:control(p.get_by_test_id("scoreboard-toggle"))
        else:p.keyboard.press("t")
        dialog=p.get_by_test_id("scoreboard-dialog");expect(dialog).to_be_visible()
        expect(toast).to_be_visible()
        assert p.evaluate("([x,y])=>!!document.elementFromPoint(x,y)?.closest('.overlay')",pos)
        before=snap();click_xy(*pos,button="left" if touch else "right");p.wait_for_timeout(100)
        expect(dialog).to_be_visible();same_actor(before,snap());assert snap()["order"]==before["order"]
        if touch:control(p.get_by_test_id("scoreboard-close"))
        else:p.keyboard.press("t")
        expect(dialog).to_have_count(0);assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"success":success,"rejection":rejection,"modalStillBlocks":True,"nativeRActual":True,"invalidENoSpend":True,"pageErrors":errors}
    finally:ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");p.add_argument("--mode",choices=MODES);a=p.parse_args()
    mouse=NativeMouse()
    try:
        with sync_playwright() as pl:
            b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
            failures=[]
            try:
                for size in SIZES:
                    for mode in ([a.mode] if a.mode else MODES):
                        try:print(json.dumps(scenario(b,mouse,a.url,size,a.smooth,a.baseline,mode),ensure_ascii=False),flush=True)
                        except Exception as e:traceback.print_exc();failures.append([size,mode,str(e)])
                assert not failures,failures
            finally:b.close()
    finally:mouse.close()
if __name__=="__main__":main()

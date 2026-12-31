"""Actual visible combat-damaged allied hero inspection and existing priorities."""
import argparse,ctypes,json,math,traceback
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844)]
MODES=["mouse","touch","locked"]
ALLY="hero-verdant-4-4";ENEMY="hero-ember-4-9";TOWER="tower-verdant-mid-t1-13"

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
    def native_same(a,b,with_camera=False):
        keys=["tick","player","order","timeScale","pointerLocked"]+(["camera"] if with_camera else [])
        assert all(a[k]==b[k] for k in keys),[k for k in keys if a[k]!=b[k]]
        assert a["timeScale"]==.5
    def relative(x,y):
        for _ in range(18):
            c=snap()["cursor"];assert c
            dx=x-c["x"];dy=y-c["y"]
            if abs(dx)<=2 and abs(dy)<=2:break
            mouse.move(round(max(-250,min(250,dx))),round(max(-250,min(250,dy))));p.wait_for_timeout(70)
        c=snap()["cursor"];assert abs(c["x"]-x)<=3 and abs(c["y"]-y)<=3,(c,x,y)
        return (c["x"],c["y"])
    def point(x,y):
        if locked:return relative(x,y)
        p.mouse.move(x,y);return (x,y)
    def click_xy(x,y,button="left"):
        if touch:
            assert button=="left";p.touchscreen.tap(x,y)
        elif locked:
            relative(x,y);mouse.click(button)
        else:p.mouse.click(x,y,button=button)
    def control(locator):
        if touch:locator.tap()
        elif locked:
            b=locator.bounding_box();assert b;click_xy(round(b["x"]+b["width"]/2),round(b["y"]+b["height"]/2))
        else:locator.click()
    try:
        print(json.dumps({"R91_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode}),flush=True)
        p.goto(url,wait_until="networkidle",timeout=20000)
        entry=lambda e:e.tap() if touch else e.click()
        if smooth:
            entry(p.get_by_test_id("display-quality-menu"));expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        entry(p.get_by_test_id("hero-ranger"));entry(p.get_by_test_id("start-game"))
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        canvas=p.get_by_test_id("battle-canvas");pause=p.get_by_test_id("pause-toggle");mm=p.get_by_test_id("minimap")
        allyPanel=p.get_by_test_id("friendly-hero-inspection");enemyPanel=p.get_by_test_id("target-inspection");towerPanel=p.get_by_test_id("friendly-tower-inspection")
        if touch:
            assert p.evaluate("document.pointerLockElement===null");entry(pause)
        else:
            p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            p.keyboard.press("p")
            if not locked:
                p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        expect(pause).to_contain_text("继续")
        assert snap()["pointerLocked"]==locked and snap()["order"]=={"type":"idle"}
        assert canvas.evaluate("(e,s)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*s))<=1",1.35 if smooth else 1)
        def tick(n):
            old=snap()["tick"];assert old<=n,(old,n)
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n,(snap()["tick"],n);p.wait_for_timeout(150);return events
        def pan(pos):
            b=mm.bounding_box();assert b
            xy=(b["x"]+math.floor(pos["x"]/3200*b["width"]+.5),b["y"]+math.floor(pos["y"]/2200*b["height"]+.5))
            assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),xy
            before=snap()
            click_xy(*xy);p.wait_for_timeout(170);native_same(before,snap())
        def screen(pos):
            b=canvas.bounding_box();cam=snap()["camera"]
            return (round(b["x"]+b["width"]/2+pos["x"]-cam["x"]),round(b["y"]+b["height"]/2+pos["y"]-cam["y"]))
        def visible(pos):
            xy=screen(pos)
            return canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy)
        def inspect(pos,click=False,with_camera=True):
            xy=screen(pos);assert visible(pos),(xy,snap()["camera"])
            before=snap()
            if touch:
                p.touchscreen.tap(*xy);p.wait_for_timeout(170)
                native_same(before,snap(),with_camera)
            else:
                q=point(*xy);p.wait_for_timeout(130);native_same(before,snap())
                before=snap()
                if click:click_xy(*q)
                p.wait_for_timeout(180);native_same(before,snap(),with_camera)
        def ally_state():
            return next(a for a in snap()["aiTactics"] if a["id"]==ALLY)
        def read_ally(expectedHp,expectedMax,level):
            a=ally_state();assert a["alive"] and abs(a["health"]-expectedHp)<1e-6 and a["maxHealth"]==expectedMax
            score=next(r for t in snap()["scoreboard"] for r in t["rows"] if r["id"]==ALLY)
            assert score["name"]=="灵杉" and score["className"]=="守卫者" and score["level"]==level
            expect(enemyPanel).to_have_count(0);expect(towerPanel).to_have_count(0)
            if baseline:expect(allyPanel).to_have_count(0)
            else:
                expect(allyPanel).to_be_visible();expect(allyPanel).to_have_attribute("data-hero-id",ALLY)
                expect(allyPanel).to_contain_text("友方英雄");expect(allyPanel).to_contain_text("灵杉");expect(allyPanel).to_contain_text(f"守卫者 Lv.{level}")
                expect(allyPanel).to_contain_text(f"{math.ceil(expectedHp)} / {expectedMax}")
                assert abs(float(allyPanel.get_attribute("data-health"))-expectedHp)<1e-6
                expect(allyPanel).to_have_attribute("data-max-health",str(expectedMax))
                b=allyPanel.bounding_box();assert b and b["x"]>=0 and b["y"]>=0 and b["x"]+b["width"]<=w+1 and b["y"]+b["height"]<=h,(b,w,h)
                assert allyPanel.evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
                assert allyPanel.evaluate("e=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===document.querySelector('[data-testid=battle-canvas]')}")
            return {"id":ALLY,"hp":expectedHp,"max":expectedMax,"level":level,"visible":visible(a["position"]),"panelPresent":not baseline}
        assert snap()["seed"]==20260728
        events=tick(486);a=ally_state();enemy=next(x for x in snap()["aiTactics"] if x["id"]==ENEMY)
        receipt=next(e for e in events if e["type"]=="damage" and e["sourceId"]==ENEMY and e["targetId"]==ALLY and e["tick"]==486)
        assert abs(receipt["amount"]-36.25)<1e-8 and a["alive"] and enemy["alive"]
        pan({"x":(a["position"]["x"]+enemy["position"]["x"])/2,"y":(a["position"]["y"]+enemy["position"]["y"])/2})
        assert visible(a["position"]) and visible(enemy["position"])
        inspect(a["position"],click=True);first=read_ally(792.1416666666709,1020,1)
        # Original enemy inspection and actual current direct attack order
        # retain priority when the ordinary pointer moves back to an ally.
        inspect(enemy["position"]);expect(enemyPanel).to_have_attribute("data-target-id",ENEMY);expect(allyPanel).to_have_count(0)
        if touch:
            control(p.get_by_test_id("attack-move-toggle"));click_xy(*screen(enemy["position"]))
        else:click_xy(*screen(enemy["position"]),button="right")
        p.wait_for_timeout(130);assert snap()["order"]=={"type":"attack","targetId":ENEMY}
        inspect(a["position"]);expect(enemyPanel).to_have_attribute("data-target-id",ENEMY);expect(enemyPanel).to_have_attribute("data-source","order");expect(allyPanel).to_have_count(0)
        stop=p.get_by_test_id("stop-command")
        observe_stop=locked and smooth and w==390
        if observe_stop:
            # Read-only event observation for the intermittently failed
            # actual 390px locked Stop gate. Do not wait for a successful
            # result or retry the native click; keep the immediate assertion.
            p.evaluate(r"""()=>{window.r91StopEvents=[];for(const n of ['mousedown','mouseup','click'])window.addEventListener(n,e=>{
              const v=document.querySelector('[data-testid=virtual-cursor]'),canvas=document.querySelector('[data-testid=battle-canvas]');
              const cursor=v?.style.transform??null,match=/translate\((-?[\d.]+)px,\s*(-?[\d.]+)px\)/.exec(cursor??'');
              const r=canvas.getBoundingClientRect(),hit=match?document.elementFromPoint(r.x+Number(match[1]),r.y+Number(match[2])):null;
              window.r91StopEvents.push({type:n,now:performance.now(),trusted:e.isTrusted,target:e.target?.closest?.('button,canvas')?.dataset?.testid??e.target?.tagName,hit:hit?.closest?.('button,canvas')?.dataset?.testid??hit?.tagName,cursor,locked:!!document.pointerLockElement,button:e.button,clientX:e.clientX,clientY:e.clientY})
            },true)}""")
        control(stop)
        immediate=snap()
        if observe_stop:
            observed=immediate["order"]=={"type":"idle"}
            if not observed:p.wait_for_timeout(250) # diagnostic after the original failed measurement only
            print(json.dumps({"R91_STOP_OBSERVATION":True,"baseline":baseline,"smooth":smooth,"button":stop.bounding_box(),"immediateOrder":immediate["order"],"immediateCursor":immediate["cursor"],"laterOrder":snap()["order"],"events":p.evaluate("window.r91StopEvents")},ensure_ascii=False),flush=True)
        assert immediate["order"]=={"type":"idle"}
        inspect(a["position"]);read_ally(792.1416666666709,1020,1)
        # A pending real aim never exposes the friendly inspection or
        # replaces the original skill/move destination.
        for testid in ["ability-Q","attack-move-toggle","move-target-toggle"]:
            btn=p.get_by_test_id(testid);control(btn);expect(p.get_by_test_id("targeting-status")).to_be_visible()
            before=snap();point(*screen(a["position"]));p.wait_for_timeout(170)
            native_same(before,snap());expect(allyPanel).to_have_count(0)
            control(btn);expect(p.get_by_test_id("targeting-status")).to_have_count(0)
        inspect(a["position"]);read_ally(792.1416666666709,1020,1)
        # A real pan to another visible friendly structure and then an
        # opposite camera corner retains the existing tower panel and clears
        # allied hero details; returning does not resurrect an old tooltip.
        tower=next(t for t in snap()["towerTactics"] if t["id"]==TOWER)
        pan(tower["position"]);inspect(tower["position"]);expect(towerPanel).to_have_attribute("data-tower-id",TOWER);expect(allyPanel).to_have_count(0)
        pan({"x":250,"y":250});assert not visible(a["position"]);expect(allyPanel).to_have_count(0)
        pan(a["position"]);assert visible(a["position"]);expect(allyPanel).to_have_count(0)
        # Explicit hover/tap on empty battlefield clears an already visible
        # ally panel without changing the native player order.
        inspect(a["position"]);read_ally(792.1416666666709,1020,1)
        clear={"x":a["position"]["x"]-150,"y":a["position"]["y"]-100};assert visible(clear)
        inspect(clear);expect(allyPanel).to_have_count(0);assert snap()["order"]=={"type":"idle"}
        # Native same-seed ally levels up and then dies; actual HP and level
        # must update on tick722 and disappear on the losing tick723.
        tick(722);a=ally_state();pan(a["position"]);inspect(a["position"])
        late=read_ally(38.56940183773594,1102,2);ev=tick(723)
        assert any(e["type"]=="death" and e["entityId"]==ALLY and e["tick"]==723 for e in ev)
        assert not ally_state()["alive"] and snap()["player"]["alive"]
        expect(allyPanel).to_have_count(0);assert snap()["order"]=={"type":"idle"}
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"mode":mode,"first":first,"late":late,"nativeDamage":receipt["amount"],"deathTick":723,"enemyPriority":True,"towerPriority":True,"aimClears":True,"offscreenClears":True,"emptyClears":True,"noNewOrderFromInspection":True,"pageErrors":errors}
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

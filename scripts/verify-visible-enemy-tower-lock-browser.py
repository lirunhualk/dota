"""Actual enemy tower already-settled attack on a currently visible allied hero."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
FIX=json.loads("{\"seed\":20260728,\"first\":{\"tick\":613,\"time\":20.433333333333508,\"event\":{\"at\":20.433333333333508,\"tick\":613,\"type\":\"attack\",\"sourceId\":\"tower-ember-bottom-t1-22\",\"targetId\":\"hero-verdant-4-4\",\"sourcePosition\":{\"x\":2635,\"y\":1650},\"targetPosition\":{\"x\":2416.8117206985694,\"y\":1518.8716960533202},\"sourceTeam\":\"ember\",\"attackStyle\":\"tower\"},\"damage\":{\"at\":20.433333333333508,\"tick\":613,\"type\":\"damage\",\"sourceId\":\"tower-ember-bottom-t1-22\",\"targetId\":\"hero-verdant-4-4\",\"amount\":65.625,\"damageType\":\"physical\",\"targetPosition\":{\"x\":2416.8117206985694,\"y\":1518.8716960533202},\"targetRadius\":25},\"tower\":{\"id\":\"tower-ember-bottom-t1-22\",\"team\":\"ember\",\"kind\":\"tower\",\"position\":{\"x\":2635,\"y\":1650},\"health\":2200,\"alive\":true,\"radius\":34,\"attackRange\":430,\"targetId\":\"hero-verdant-4-4\",\"lane\":\"bottom\"},\"target\":{\"id\":\"hero-verdant-4-4\",\"team\":\"verdant\",\"kind\":\"hero\",\"name\":\"灵杉\",\"position\":{\"x\":2416.8117206985694,\"y\":1518.8716960533202},\"health\":667.1083333333443,\"alive\":true,\"radius\":25,\"lane\":\"bottom\"},\"preview\":{\"towerId\":\"tower-ember-bottom-t1-22\",\"centerRange\":455,\"centerDistance\":2228.547733390514,\"inRange\":false,\"targetLocked\":true,\"playerLocked\":false,\"predictedPlayerTarget\":false,\"targetKind\":\"hero\",\"cooldown\":1.05},\"excluded\":4},\"invalid\":{\"tick\":654,\"time\":21.800000000000242,\"tower\":{\"id\":\"tower-ember-bottom-t1-22\",\"team\":\"ember\",\"kind\":\"tower\",\"position\":{\"x\":2635,\"y\":1650},\"health\":2200,\"alive\":true,\"radius\":34,\"attackRange\":430,\"targetId\":\"creep-verdant-bottom-melee-33\",\"lane\":\"bottom\"},\"target\":{\"id\":\"hero-verdant-4-4\",\"team\":\"verdant\",\"kind\":\"hero\",\"name\":\"灵杉\",\"position\":{\"x\":2552.62679880427,\"y\":1199.122766668342},\"health\":519.8416666666798,\"alive\":true,\"radius\":25,\"lane\":\"bottom\"},\"preview\":{\"towerId\":\"tower-ember-bottom-t1-22\",\"centerRange\":455,\"centerDistance\":2228.547733390514,\"inRange\":false,\"targetLocked\":true,\"playerLocked\":false,\"predictedPlayerTarget\":false,\"targetKind\":\"creep\",\"cooldown\":0.75},\"events\":[]}}")
TOWER=FIX["first"]["tower"]["id"];ALLY=FIX["first"]["target"]["id"]
INIT="""()=>{const proto=CanvasRenderingContext2D.prototype,paths=new WeakMap();window.r131Lines=[];
const begin=proto.beginPath,move=proto.moveTo,line=proto.lineTo,stroke=proto.stroke;
const on=c=>c.canvas?.dataset?.testid==='battle-canvas';
proto.beginPath=function(){const r=begin.call(this);if(on(this))paths.set(this,[]);return r;};
proto.moveTo=function(x,y){const r=move.call(this,x,y);if(on(this))paths.get(this)?.push(['M',x,y]);return r;};
proto.lineTo=function(x,y){const r=line.call(this,x,y);if(on(this))paths.get(this)?.push(['L',x,y]);return r;};
proto.stroke=function(...args){const r=stroke.apply(this,args);if(on(this)&&this.strokeStyle==='#ff886f'&&this.lineWidth===2&&this.globalAlpha>0){const d=paths.get(this);if(d?.length===2&&d[0][0]==='M'&&d[1][0]==='L'){window.r131Lines.push({path:d.slice(),color:this.strokeStyle,width:this.lineWidth,alpha:this.globalAlpha});if(window.r131Lines.length>400)window.r131Lines.splice(0,200);}}return r;};}"""
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)));p.add_init_script("("+INIT+")()")
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续");assert p.evaluate("document.pointerLockElement===null")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");threat=p.get_by_test_id("tower-inspection-threat");cue=p.get_by_test_id("inspected-enemy-tower-lock")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        assert snap()["seed"]==FIX["seed"] and snap()["timeScale"]==.5
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        def tick(n):
            before=snap()["tick"];assert before<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-before);assert snap()["tick"]==n;p.wait_for_timeout(150);return ev
        def cam(x,y):
            r=mm.bounding_box();pt=(r["x"]+math.floor(x/3200*r["width"]+.5),r["y"]+math.floor(y/2200*r["height"]+.5))
            assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt);p.mouse.click(*pt);p.wait_for_timeout(160)
        def screen(pos):
            c=snap()["camera"];r=canvas.bounding_box();return (r["x"]+r["width"]/2+pos["x"]-c["x"],r["y"]+r["height"]/2+pos["y"]-c["y"])
        def vis(pos):
            pt=screen(pos);return 0<=pt[0]<w and 0<=pt[1]<h and canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt)
        def tower():return next(t for t in snap()["towerTactics"] if t["id"]==TOWER)
        def hero():return next(h for h in snap()["aiTactics"] if h["id"]==ALLY)
        def same(a):
            z=snap();assert all(a[k]==z[k] for k in ("player","order","tick","timeScale","camera")),(a,z)
        def inspect():
            assert vis(tower()["position"]),(screen(tower()["position"]),snap()["camera"]);a=snap();p.mouse.move(*screen(tower()["position"]));expect(panel).to_have_attribute("data-target-id",TOWER);expect(panel).to_have_attribute("data-source","hover");expect(threat).to_contain_text("塔射程外");expect(panel).to_contain_text("2200 / 2200");expect(panel).to_contain_text("你的普攻");same(a)
        def check(show):
            if baseline or not show:expect(cue).to_have_count(0);return None
            expect(cue).to_have_attribute("data-target-id",ALLY);expect(cue).to_have_text("当前可见锁定：灵杉")
            r=cue.bounding_box();assert r and r["x"]>=0 and r["y"]>=0 and r["x"]+r["width"]<=w+1 and r["y"]+r["height"]<=h+1
            assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&getComputedStyle(e).pointerEvents==='none'")
            for item in [mm,pause,p.get_by_test_id("stop-command"),p.get_by_test_id("speed-toggle"),p.get_by_test_id("recenter-hero"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                b=item.bounding_box();assert b;assert not (min(r["x"]+r["width"],b["x"]+b["width"])-max(r["x"],b["x"])>1 and min(r["y"]+r["height"],b["y"]+b["height"])-max(r["y"],b["y"])>1),(r,b)
            return r
        cam(2525,1585);tick(612)
        assert vis(tower()["position"]) and vis(hero()["position"]),(screen(tower()["position"]),screen(hero()["position"]))
        p.evaluate("window.r131Lines=[]");ev=tick(613)
        e=next(x for x in ev if x["type"]=="attack" and x["sourceId"]==TOWER and x["targetId"]==ALLY)
        d=next(x for x in ev if x["type"]=="damage" and x["sourceId"]==TOWER and x["targetId"]==ALLY)
        assert e==FIX["first"]["event"] and d==FIX["first"]["damage"],(e,d)
        assert tower()["targetId"]==ALLY and tower()["alive"] and hero()["alive"] and abs(hero()["health"]-FIX["first"]["target"]["health"])<1e-7
        inspect();assert vis(hero()["position"]);frm=screen(e["sourcePosition"]);to=screen(e["targetPosition"])
        m=[x for x in p.evaluate("window.r131Lines") if all(abs(x["path"][i][j+1]-v[j])<.02 for i,v in enumerate((frm,to)) for j in (0,1))]
        assert m,(frm,to,len(p.evaluate("window.r131Lines")))
        geom=check(True);oldText=threat.inner_text();before=snap();p.wait_for_timeout(650);same(before);check(True)
        for bid in ("ability-Q","attack-move-toggle","move-target-toggle"):
            a=snap();button=p.get_by_test_id(bid);button.tap();expect(p.get_by_test_id("targeting-status")).to_be_visible()
            p.mouse.move(*screen(tower()["position"]));expect(cue).to_have_count(0);same(a)
            button.tap();expect(p.get_by_test_id("targeting-status")).to_have_count(0);inspect();check(True);same(a)
        # The real lock is still valid at tick 653 after the ally retreats.
        cam(2610,1428);tick(653);assert tower()["targetId"]==ALLY and hero()["alive"];inspect();assert vis(hero()["position"]),(screen(hero()["position"]),snap()["camera"]);check(True)
        # At the same native tick, pan until only the tower is visible.
        cam(2610,1740);assert tower()["targetId"]==ALLY and hero()["alive"] and not vis(hero()["position"]);inspect();check(False)
        # Pan back with both visible, actual lock remains—not a hidden cache.
        cam(2610,1428);inspect();assert vis(hero()["position"]);check(True)
        tick(654);assert tower()["targetId"]==FIX["invalid"]["tower"]["targetId"] and hero()["alive"];inspect();check(False)
        # Actual ordinary direct attack targeting still works, with no stale
        # ally identity; S clears, and empty hover clears the old panel.
        p.mouse.click(*screen(tower()["position"]),button="right");assert snap()["order"]=={"type":"attack","targetId":TOWER}
        cam(800,1000);p.mouse.move(*screen({"x":800,"y":1000}));expect(panel).to_have_attribute("data-target-id",TOWER);expect(panel).to_have_attribute("data-source","order");check(False)
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"};p.mouse.move(*screen({"x":800,"y":1000}));expect(panel).to_have_count(0)
        assert not errors and snap()["timeScale"]==.5
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"actualTick":613,"tower":TOWER,"ally":ALLY,"nativeDamage":d["amount"],"actualHP":FIX["first"]["target"]["health"],"nativeTracer":m[-1],"oldThreatText":oldText,"visibleCue":not baseline,"cueGeometry":geom,"pauseRetained":True,"allThreeAimControls":True,"hiddenAt653":True,"visibleAgainAt653":True,"realLockSwitch654":tower()["targetId"],"nativeInputPreserved":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print("R131_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

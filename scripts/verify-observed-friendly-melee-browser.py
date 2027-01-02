"""Actual first legal visible non-player ally settled attack, old enemy cue, expiry and pan."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
FIX=json.loads("{\"seed\":20260728,\"player\":\"hero-verdant-1-1\",\"first\":{\"tick\":525,\"time\":17.50000000000003,\"event\":{\"at\":17.50000000000003,\"tick\":525,\"type\":\"attack\",\"sourceId\":\"hero-verdant-2-2\",\"targetId\":\"hero-ember-1-6\",\"sourcePosition\":{\"x\":888.6719023615426,\"y\":416.2538090343842},\"targetPosition\":{\"x\":994.5123758337998,\"y\":396.9295437367779},\"sourceTeam\":\"verdant\",\"attackStyle\":\"melee\"},\"damage\":{\"at\":17.50000000000003,\"tick\":525,\"type\":\"damage\",\"sourceId\":\"hero-verdant-2-2\",\"targetId\":\"hero-ember-1-6\",\"amount\":36.25,\"damageType\":\"physical\",\"targetPosition\":{\"x\":994.5123758337998,\"y\":396.9295437367779},\"targetRadius\":25},\"source\":{\"id\":\"hero-verdant-2-2\",\"kind\":\"hero\",\"team\":\"verdant\",\"alive\":true,\"position\":{\"x\":888.6719023615426,\"y\":416.2538090343842},\"health\":173.80100000000266,\"name\":\"岩卫\",\"radius\":25,\"lane\":\"top\",\"creepType\":null},\"target\":{\"id\":\"hero-ember-1-6\",\"kind\":\"hero\",\"team\":\"ember\",\"alive\":true,\"position\":{\"x\":994.5123758337998,\"y\":396.9295437367779},\"health\":766.0166666666721,\"name\":\"赤烬\",\"radius\":25,\"lane\":\"top\",\"creepType\":null},\"camera\":{\"x\":941.5921390976712,\"y\":406.591676385581},\"priorSameSource\":null,\"nonqual\":28},\"after\":[],\"expire\":{\"tick\":562,\"time\":18.733333333333423,\"last\":{\"at\":17.50000000000003,\"tick\":525,\"type\":\"attack\",\"sourceId\":\"hero-verdant-2-2\",\"targetId\":\"hero-ember-1-6\",\"sourcePosition\":{\"x\":888.6719023615426,\"y\":416.2538090343842},\"targetPosition\":{\"x\":994.5123758337998,\"y\":396.9295437367779},\"sourceTeam\":\"verdant\",\"attackStyle\":\"melee\"},\"source\":{\"id\":\"hero-verdant-2-2\",\"kind\":\"hero\",\"team\":\"verdant\",\"alive\":true,\"position\":{\"x\":787.4069962657156,\"y\":660.6950554949208},\"health\":276.5176666666692,\"name\":\"岩卫\",\"radius\":25,\"lane\":\"top\",\"creepType\":null},\"target\":{\"id\":\"hero-ember-1-6\",\"kind\":\"hero\",\"team\":\"ember\",\"alive\":true,\"position\":{\"x\":833.7322862390325,\"y\":572.0724426419469},\"health\":768.4833333333407,\"name\":\"赤烬\",\"radius\":25,\"lane\":\"top\",\"creepType\":null},\"inspect\":{\"id\":\"hero-verdant-2-2\",\"name\":\"岩卫\",\"heroClass\":\"guardian\",\"level\":1,\"health\":276.5176666666692,\"maxHealth\":1020}}}")
SOURCE=FIX["first"]["source"]["id"];TARGET=FIX["first"]["target"]["id"]
SIZES=[(1368,912),(1024,768),(390,844)]
INIT="""()=>{const proto=CanvasRenderingContext2D.prototype,paths=new WeakMap();window.r129Lines=[];
const begin=proto.beginPath,move=proto.moveTo,line=proto.lineTo,stroke=proto.stroke;
const on=c=>c.canvas?.dataset?.testid==='battle-canvas';
proto.beginPath=function(){const r=begin.call(this);if(on(this))paths.set(this,[]);return r;};
proto.moveTo=function(x,y){const r=move.call(this,x,y);if(on(this))paths.get(this)?.push(['M',x,y]);return r;};
proto.lineTo=function(x,y){const r=line.call(this,x,y);if(on(this))paths.get(this)?.push(['L',x,y]);return r;};
proto.stroke=function(...args){const r=stroke.apply(this,args);if(on(this)&&this.strokeStyle==='#69e5a7'&&this.lineWidth===2&&this.globalAlpha>0){const d=paths.get(this);if(d?.length===2&&d[0][0]==='M'&&d[1][0]==='L'){window.r129Lines.push({path:d.slice(),color:this.strokeStyle,width:this.lineWidth,alpha:this.globalAlpha});if(window.r129Lines.length>400)window.r129Lines.splice(0,200);}}return r;};}"""
def scenario(b,url,w,h,smooth,baseline,treatment):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)));p.add_init_script("("+INIT+")()")
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续");assert p.evaluate("document.pointerLockElement===null")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("friendly-hero-inspection");enemy=p.get_by_test_id("target-inspection");old=p.get_by_test_id("observed-enemy-action");cue=p.get_by_test_id("observed-friendly-action")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        assert snap()["seed"]==FIX["seed"] and snap()["timeScale"]==.5
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(150);return ev
        def camera(x,y):
            box=mm.bounding_box();at=(box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5));assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",at)
            p.mouse.click(*at);p.wait_for_timeout(160)
        def screen(position,visible=True):
            c=snap()["camera"];r=canvas.bounding_box();pt=(r["x"]+r["width"]/2+position["x"]-c["x"],r["y"]+r["height"]/2+position["y"]-c["y"])
            if visible:assert 0<=pt[0]<w and 0<=pt[1]<h and canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt),(pt,c,position)
            return pt
        def hero(id):
            q=next(h for h in snap()["aiTactics"] if h["id"]==id);assert q["alive"];return q
        def inspect(id,ally):
            q=hero(id);p.mouse.move(*screen(q["position"]));expect(panel if ally else enemy).to_have_attribute("data-hero-id" if ally else "data-target-id",id);return q
        def settled(ev,source,target):
            a=[e for e in ev if e["type"]=="attack" and e["sourceId"]==source and e["targetId"]==target];assert len(a)==1,(source,target,ev)
            e=a[0];dam=[d for d in ev if d["type"]=="damage" and d["sourceId"]==source and d["targetId"]==target and d["amount"]>0];assert dam,(e,ev)
            return e,dam[0]
        def check(allowed):
            if baseline or not allowed:expect(cue).to_have_count(0);return None
            expect(cue).to_have_attribute("data-action-source",SOURCE);expect(cue).to_have_attribute("data-action-target",TARGET);expect(cue).to_have_attribute("data-action-kind","attack");expect(cue).to_have_text("最近普攻 → 赤烬")
            box=cue.bounding_box();assert box and 0<=box["x"] and 0<=box["y"] and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1,box
            assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&getComputedStyle(e).pointerEvents==='none'")
            for item in [mm,pause,p.get_by_test_id("stop-command"),p.get_by_test_id("speed-toggle"),p.get_by_test_id("recenter-hero"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                r=item.bounding_box();assert r
                assert not(min(box["x"]+box["width"],r["x"]+r["width"])-max(box["x"],r["x"])>1 and min(box["y"]+box["height"],r["y"]+r["height"])-max(box["y"],r["y"])>1),(box,r)
            return box
        # Original current enemy observation stays intact, on its published fixture.
        enemy_source="hero-ember-4-9";enemy_target="hero-verdant-4-4"
        camera(2265,1785);tick(485);inspect(enemy_source,False);expect(old).to_have_count(0)
        event,damage=settled(tick(486),enemy_source,enemy_target);screen(event["sourcePosition"]);screen(event["targetPosition"])
        inspect(enemy_source,False);expect(old).to_have_attribute("data-action-source",enemy_source);expect(old).to_have_attribute("data-action-target",enemy_target);expect(old).to_contain_text("最近普攻 → 灵杉")
        # Freeze camera at a single point covering first action AND expiry
        # for even the narrow viewport; both actual endpoints must hit canvas.
        camera(890,525);tick(524);inspect(SOURCE,True);expect(cue).to_have_count(0)
        p.evaluate("window.r129Lines=[]");events=tick(525)
        e,d=settled(events,SOURCE,TARGET)
        assert e["tick"]==525 and e["attackStyle"]=="melee" and abs(d["amount"]-36.25)<1e-7
        for k,v in [("sourcePosition",FIX["first"]["event"]["sourcePosition"]),("targetPosition",FIX["first"]["event"]["targetPosition"])]:assert abs(e[k]["x"]-v["x"])<1e-7 and abs(e[k]["y"]-v["y"])<1e-7
        from_pt=screen(e["sourcePosition"]);to_pt=screen(e["targetPosition"]);source=inspect(SOURCE,True);target=hero(TARGET);screen(target["position"])
        assert abs(source["health"]-FIX["first"]["source"]["health"])<1e-7 and abs(target["health"]-FIX["first"]["target"]["health"])<1e-7
        lines=p.evaluate("window.r129Lines");matches=[a for a in lines if abs(a["path"][0][1]-from_pt[0])<.01 and abs(a["path"][0][2]-from_pt[1])<.01 and abs(a["path"][1][1]-to_pt[0])<.01 and abs(a["path"][1][2]-to_pt[1])<.01]
        assert matches,(from_pt,to_pt,lines[-20:])
        geom=check(True);before=snap();p.wait_for_timeout(1500);assert snap()["tick"]==525;check(True)
        if treatment=="pan":
            camera(245,1970)
            for q in (source,target):
                x,y=screen(q["position"],False);assert x<0 or x>=w or y<0 or y>=h
            expect(cue).to_have_count(0)
            camera(890,525);inspect(SOURCE,True);screen(hero(TARGET)["position"]);check(False)
            assert snap()["tick"]==525 and snap()["player"]==before["player"]
        else:
            # Same fixed native source casts W at530 and E at536. The
            # observed melee must disappear on that real newer action,
            # not be shown as if no intervening action had happened.
            for n in (529,530,536,543,549,555,561):
                ev=tick(n);assert not any(a["type"]=="attack" and a["sourceId"]==SOURCE for a in ev)
                screen(hero(SOURCE)["position"]);screen(hero(TARGET)["position"])
                if n==529:
                    inspect(SOURCE,True);check(True)
                elif n in (530,536):
                    expected="W" if n==530 else "E"
                    assert any(a["type"]=="cast" and a["tick"]==n and a["heroId"]==SOURCE and a["slot"]==expected for a in ev)
                    inspect(SOURCE,True);check(False)
            inspect(SOURCE,True);check(False)
            ev=tick(562);assert not any(a["type"]=="attack" and a["sourceId"]==SOURCE for a in ev)
            a=inspect(SOURCE,True);q=hero(TARGET);screen(q["position"])
            for stateHero,z in [(a,FIX["expire"]["source"]),(q,FIX["expire"]["target"])]:assert abs(stateHero["position"]["x"]-z["position"]["x"])<1e-7 and abs(stateHero["position"]["y"]-z["position"]["y"])<1e-7 and abs(stateHero["health"]-z["health"])<1e-7
            check(False)
        assert snap()["order"]=={"type":"idle"} and snap()["timeScale"]==.5 and not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"treatment":treatment,"source":SOURCE,"target":TARGET,"actualAttackTick":525,"actualDamage":d["amount"],"actualSourceHP":source["health"],"actualTargetHP":target["health"],"actualTracer":matches[-1],"visibleCue":not baseline,"cueGeometry":geom,"pauseRetains":True,"newActionOrPanClears":True,"supersededBeforeExpiry":treatment!="pan","oldEnemyCue":True,"nativePlayerOrderUnchanged":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in SIZES:
                for t in ("supersede","pan"):print("R129_RESULT "+json.dumps(scenario(b,args.url,w,h,args.smooth,args.baseline,t),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

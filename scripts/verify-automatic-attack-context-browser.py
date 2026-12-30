"""Real native A/H automatic attacks distinguished from independent hover."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,mode,baseline):
    p=b.new_page(viewport={"width":1368,"height":912},has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle");p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");auto=p.get_by_test_id("automatic-attack-context");locked=p.get_by_test_id("locked-attack-context");hold=p.get_by_test_id("hold-position");a=p.get_by_test_id("attack-move-toggle");stop=p.get_by_test_id("stop-command");banner=p.get_by_test_id("targeting-status")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(130);return events
        def mapxy(x,y):
            b=mm.bounding_box();return (b["x"]+math.floor(x/3200*b["width"]+.5),b["y"]+math.floor(y/2200*b["height"]+.5))
        def pan(x,y):p.mouse.click(*mapxy(x,y));p.wait_for_timeout(160)
        def xy(pos):
            b=canvas.bounding_box();cam=snap()["camera"];return (b["x"]+b["width"]/2+pos["x"]-cam["x"],b["y"]+b["height"]/2+pos["y"]-cam["y"])
        def visible(pos):
            return canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy(pos))
        def entity(id,s=None):
            s=s or snap();return next(x for x in s["aiTactics"]+s["creepTactics"]+s["towerTactics"] if x["id"]==id)
        def hover(pos):
            pt=xy(pos);assert visible(pos),(pos,pt,snap()["camera"]);p.mouse.move(*pt);p.wait_for_timeout(180)
        tick(30);assert mm.bounding_box()["width"]==204;p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(150)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        tick(255)
        if mode=="hold":hold.tap()
        else:a.tap();expect(banner).to_contain_text("攻击移动");p.touchscreen.tap(*mapxy(1920,680));expect(banner).to_have_count(0)
        s=snap();assert s["order"]["type"]==mode;events=tick(294);s=snap();own=next(r["id"] for t in s["scoreboard"] for r in t["rows"] if r["isPlayer"])
        actual=s["order"]["targetId"];shot=next(e for e in events if e["type"]=="attack" and e["sourceId"]==own and e["targetId"]==actual)
        assert actual==("hero-ember-3-8" if mode=="hold" else "creep-ember-mid-melee-41"),(s["order"],events)
        other="creep-ember-mid-ranged-44" if mode=="hold" else "hero-ember-3-8";target=entity(actual,s);otherEntity=entity(other,s);assert target["alive"] and otherEntity["alive"]
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(150)
        pan((target["position"]["x"]+otherEntity["position"]["x"])/2,(target["position"]["y"]+otherEntity["position"]["y"])/2)
        assert visible(target["position"]);hover(otherEntity["position"]);expect(panel).to_have_attribute("data-target-id",other);expect(panel).to_have_attribute("data-source","hover");expect(locked).to_have_count(0)
        assert snap()["order"]==s["order"] and snap()["player"]==s["player"] and snap()["tick"]==294
        if baseline:expect(auto).to_have_count(0)
        else:
            expect(auto).to_be_visible();expect(auto).to_have_attribute("data-auto-id",actual);expect(auto).to_have_attribute("data-auto-mode",mode)
            expect(auto).to_contain_text("原地防守" if mode=="hold" else "沿途交战");expect(auto).to_contain_text("不追击" if mode=="hold" else "继续前进")
            box=auto.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h
            assert auto.evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
            for o in [mm,p.get_by_test_id("pause-toggle"),hold,a,stop,*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                bb=o.bounding_box();assert bb
                assert not(min(box["x"]+box["width"],bb["x"]+bb["width"])-max(box["x"],bb["x"])>1 and min(box["y"]+box["height"],bb["y"]+bb["height"])-max(box["y"],bb["y"])>1)
        # Hovering the actual target itself retains its original details, no duplicate line.
        hover(target["position"]);expect(panel).to_have_attribute("data-target-id",actual);expect(auto).to_have_count(0)
        hover(otherEntity["position"]);expect(panel).to_have_attribute("data-target-id",other)
        if not baseline:expect(auto).to_have_attribute("data-auto-id",actual)
        # Actual new aimed skill suppresses the context, cancel restores prior real order.
        q=p.get_by_test_id("ability-Q");q.tap();expect(banner).to_contain_text("贯风箭");expect(auto).to_have_count(0);q.tap();hover(otherEntity["position"])
        assert snap()["order"]==s["order"]
        if not baseline:expect(auto).to_have_attribute("data-auto-id",actual)
        # Offscreen auto target must not be exposed by this new cue; existing hover remains.
        pan(2570,345);tower=next(x for x in snap()["towerTactics"] if x["position"]=={"x":2570,"y":345});hover(tower["position"]);expect(panel).to_have_attribute("data-target-id",tower["id"]);assert not visible(target["position"]);expect(auto).to_have_count(0)
        pan((target["position"]["x"]+otherEntity["position"]["x"])/2,(target["position"]["y"]+otherEntity["position"]["y"])/2);hover(otherEntity["position"])
        if not baseline:expect(auto).to_have_attribute("data-auto-id",actual)
        stop.tap();assert snap()["order"]=={"type":"idle"};expect(auto).to_have_count(0);assert not errors,errors
        print(json.dumps({"viewport":[w,h],"mode":mode,"baseline":baseline,"nativeAutoTarget":actual,"separateHover":other,"shotTick":shot["tick"],"nativeOrderUnchanged":True,"actualTargetVisible":True,"automaticContext":not baseline,"skillAimAndOffscreenClear":True,"stopClears":True,"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for mode in ["hold","attackMove"]:scenario(b,args.url,w,h,mode,args.baseline)
        finally:b.close()

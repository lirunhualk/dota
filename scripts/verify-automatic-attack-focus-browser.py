"""Actual own H/A native currently engaged targets can be focused without an order."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,mode,baseline,smooth):
    p=b.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");hold=p.get_by_test_id("hold-position");a=p.get_by_test_id("attack-move-toggle");stop=p.get_by_test_id("stop-command");banner=p.get_by_test_id("targeting-status");button=p.get_by_test_id("focus-attack-target")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(130);return events
        def mapxy(x,y):
            q=mm.bounding_box();return (q["x"]+math.floor(x/3200*q["width"]+.5),q["y"]+math.floor(y/2200*q["height"]+.5))
        def pan(x,y):p.mouse.click(*mapxy(x,y));p.wait_for_timeout(160)
        def xy(pos):
            q=canvas.bounding_box();cam=snap()["camera"];return (q["x"]+q["width"]/2+pos["x"]-cam["x"],q["y"]+q["height"]/2+pos["y"]-cam["y"])
        def visible(pos):
            return canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy(pos))
        def entity(id,s=None):
            s=s or snap();return next(x for x in s["aiTactics"]+s["creepTactics"]+s["towerTactics"] if x["id"]==id)
        def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
        def same(s):
            now=snap();assert now["order"]==s["order"] and now["player"]==s["player"] and now["tick"]==s["tick"] and now["timeScale"]==s["timeScale"]==.5,(s,now)
        def hover(pos):
            point=xy(pos);assert visible(pos),(pos,point,snap()["camera"]);p.mouse.move(*point);p.wait_for_timeout(180)
        def center_input():
            x,y=round(w*.45),round(h*.43);p.mouse.move(w*.40,h*.41);p.mouse.move(x,y);p.wait_for_timeout(120)
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y]);canvas.focus()
        def clamp(pos):return {"x":max(w/2,min(3200-w/2,pos["x"])),"y":max(h/2,min(2200-h/2,pos["y"]))}
        tick(30);assert mm.bounding_box()["width"]==204;p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(150)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        tick(255)
        if mode=="hold":hold.tap()
        else:a.tap();expect(banner).to_contain_text("攻击移动");p.touchscreen.tap(*mapxy(1920,680));expect(banner).to_have_count(0)
        assert snap()["order"]["type"]==mode
        events=tick(294);s=snap();own=next(r["id"] for t in s["scoreboard"] for r in t["rows"] if r["isPlayer"])
        actual=s["order"]["targetId"];shot=next(e for e in events if e["type"]=="attack" and e["sourceId"]==own and e["targetId"]==actual)
        assert actual==("hero-ember-3-8" if mode=="hold" else "creep-ember-mid-melee-41"),(s["order"],events)
        target=entity(actual,s);assert target["alive"] and target["team"]=="ember"
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(150)
        if smooth:assert canvas.evaluate("e=>e.width===Math.round(e.getBoundingClientRect().width*1.35) && window.devicePixelRatio===2")
        pan(target["position"]["x"],target["position"]["y"]);hover(target["position"]);expect(panel).to_have_attribute("data-target-id",actual)
        view=snap()["inspection"]["preview"];assert view["inRange"] and view["blocked"] is None,view
        same(s)
        pan(2570,345);center_input();assert not visible(target["position"]);old=snap()["camera"]
        assert dist(old,clamp(target["position"]))>200
        p.evaluate("""window.r82Keys=[];window.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='f')window.r82Keys.push({key:e.key,trusted:e.isTrusted,prevented:e.defaultPrevented})})""")
        if baseline:expect(button).to_be_disabled()
        else:expect(button).to_be_enabled()
        p.keyboard.press("f");p.wait_for_timeout(180);after=snap()["camera"];ev=p.evaluate("window.r82Keys");assert ev and all(e["trusted"] and e["prevented"] for e in ev),ev
        if baseline:assert dist(old,after)<2,(old,after)
        else:
            assert dist(clamp(target["position"]),after)<2,(target,after,clamp(target["position"]))
            assert visible(target["position"])
        same(s)
        # Pointer control follows the same actual target and does not create
        # a new order. Disabled historical button cannot be activated.
        pan(2570,345);center_input();old2=snap()["camera"]
        if baseline:expect(button).to_be_disabled()
        else:
            q=button.bounding_box();assert q and button.evaluate("(e,p)=>document.elementFromPoint(...p)===e||e.contains(document.elementFromPoint(...p))",[q["x"]+q["width"]/2,q["y"]+q["height"]/2])
            if w==390:button.tap()
            else:button.click()
            p.wait_for_timeout(180);pointer_after=snap()["camera"];assert dist(clamp(target["position"]),pointer_after)<2 and visible(target["position"]);same(s)
        stop.tap();assert snap()["order"]=={"type":"idle"};expect(button).to_be_disabled()
        pan(2570,345);center_input();stopped=snap()["camera"];p.keyboard.press("f");p.wait_for_timeout(180);assert dist(stopped,snap()["camera"])<2 and snap()["order"]=={"type":"idle"}
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"mode":mode,"smooth":smooth,"baseline":baseline,"nativeAutoTarget":actual,"shotTick":shot["tick"],"nativeInRange":view["inRange"],"actualEdgeDistance":view["edgeDistance"],"actualRange":view["range"],"cameraKeyboardTravel":dist(old,after),"pointerInput":"touch" if w==390 else "mouse","cameraPointerTravelAfterFocus":None if baseline else dist(old2,pointer_after),"nativeOrderUnchanged":True,"stopCleared":True,"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for mode in ["hold","attackMove"]:scenario(b,args.url,w,h,mode,args.baseline,args.smooth)
        finally:b.close()

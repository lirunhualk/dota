"""Real committed player order stays distinct from temporary targeting buttons."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
LABELS={"idle":"待命","move":"移动","attack":"锁定攻击","hold":"防守","attackMove":"攻击移动","dead":"阵亡","ended":"对局结束"}
def scenario(b,url,w,h,mode,baseline,smooth):
    p=b.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");hold=p.get_by_test_id("hold-position");a=p.get_by_test_id("attack-move-toggle");m=p.get_by_test_id("move-target-toggle");q=p.get_by_test_id("ability-Q");stop=p.get_by_test_id("stop-command");banner=p.get_by_test_id("targeting-status");cue=p.get_by_test_id("player-command-status")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            events=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(130);return events
        def mapxy(x,y):
            box=mm.bounding_box();return (box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5))
        def pan(x,y):p.mouse.click(*mapxy(x,y));p.wait_for_timeout(160)
        def xy(pos):
            box=canvas.bounding_box();cam=snap()["camera"];return(box["x"]+box["width"]/2+pos["x"]-cam["x"],box["y"]+box["height"]/2+pos["y"]-cam["y"])
        def visible(pos):return canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy(pos))
        def entity(id,s=None):
            s=s or snap();return next(x for x in s["aiTactics"]+s["creepTactics"]+s["towerTactics"] if x["id"]==id)
        actuals=[]
        def check(kind,phase=""):
            s=snap()
            if kind=="dead":assert not s["player"]["alive"],s["player"]
            elif kind=="ended":assert s["status"]!="playing",s["status"]
            else:assert s["order"]["type"]==kind,s["order"]
            if baseline:expect(cue).to_have_count(0)
            else:
                expect(cue).to_have_attribute("data-order",kind);expect(cue).to_contain_text(LABELS[kind])
                if phase:expect(cue).to_have_attribute("data-phase",phase)
            actuals.append({"kind":kind,"phase":phase,"tick":s["tick"],"order":s["order"]})
        check("idle")
        tick(30);assert mm.bounding_box()["width"]==204;p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(150);check("move")
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        # A pending selection must not overwrite the actual native move.
        a.tap();expect(a).to_have_attribute("aria-pressed","true");expect(banner).to_contain_text("攻击移动");check("move");a.tap();expect(banner).to_have_count(0)
        tick(255)
        if mode=="hold":hold.tap();check("hold","unengaged")
        else:
            a.tap();expect(banner).to_contain_text("攻击移动");p.touchscreen.tap(*mapxy(1920,680));expect(banner).to_have_count(0);expect(a).to_have_attribute("aria-pressed","false");check("attackMove","unengaged")
        events=tick(294);s=snap();own=next(r["id"] for t in s["scoreboard"] for r in t["rows"] if r["isPlayer"])
        actual=s["order"]["targetId"];shot=next(e for e in events if e["type"]=="attack" and e["sourceId"]==own and e["targetId"]==actual)
        assert actual==("hero-ember-3-8" if mode=="hold" else "creep-ember-mid-melee-41"),(s["order"],events)
        check(mode,"engaged")
        target=entity(actual,s);assert target["alive"]
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160)
        if smooth:assert canvas.evaluate("e=>e.width===Math.round(e.getBoundingClientRect().width*1.35)")
        hero=p.locator(".hero-status");geom=hero.evaluate("""e=>{const r=e.getBoundingClientRect();return {top:r.top,bottom:r.bottom,height:r.height,client:e.clientHeight,scroll:e.scrollHeight,goldBottom:e.querySelector('.gold-line').getBoundingClientRect().bottom}}""")
        pan(2570,345);assert not visible(target["position"]);check(mode,"engaged")
        # Q/M pending leave currently executed H/A alone, and real tap on
        # a passive status strip must never change native order or aim.
        q.tap();expect(banner).to_contain_text("贯风箭");check(mode,"engaged")
        if not baseline:
            expect(cue).to_be_visible();box=cue.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1
            assert cue.evaluate("e=>{const r=e.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2),h=e.closest('.hero-status').getBoundingClientRect();return !!t&&(t===e||e.contains(t))&&e.scrollWidth<=e.clientWidth+1&&r.bottom<=h.bottom+.5&&parseFloat(getComputedStyle(e.querySelector('strong')).fontSize)>=10}")
            before=snap();p.touchscreen.tap(box["x"]+box["width"]/2,box["y"]+box["height"]/2);expect(banner).to_contain_text("贯风箭")
            after=snap();assert before["player"]==after["player"] and before["order"]==after["order"] and before["tick"]==after["tick"]
            for o in [mm,a,m,hold,stop,p.get_by_test_id("player-experience"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                bb=o.bounding_box();assert bb
                assert not(min(box["x"]+box["width"],bb["x"]+bb["width"])-max(box["x"],bb["x"])>1 and min(box["y"]+box["height"],bb["y"]+bb["height"])-max(box["y"],bb["y"])>1)
                assert o.evaluate("e=>{const r=e.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!t&&(t===e||e.contains(t))}")
        if not baseline and w==1368 and mode=="hold":
            extra_geometry=[]
            for ww,hh in [(684,768),(760,700),(900,700),(1368,500),(1024,500),(1368,650),(1024,650)]:
                p.set_viewport_size({"width":ww,"height":hh});p.wait_for_timeout(140)
                check(mode,"engaged")
                g=cue.evaluate("""e=>{const r=e.getBoundingClientRect(),h=e.closest('.hero-status').getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {x:r.x,y:r.y,w:r.width,h:r.height,bottom:r.bottom,panelBottom:h.bottom,scroll:e.scrollWidth,client:e.clientWidth,hit:!!t&&(t===e||e.contains(t)),font:parseFloat(getComputedStyle(e.querySelector('strong')).fontSize)}}""")
                panels=p.locator(".hud-bottom>.hud-panel").evaluate_all("""es=>es.map(e=>{const r=e.getBoundingClientRect();return {name:e.className,top:r.top,bottom:r.bottom,left:r.left,right:r.right,height:r.height}})""")
                print(json.dumps({"R83_VIEWPORT_GEOMETRY":[ww,hh],"smooth":smooth,"cue":g,"panels":panels},ensure_ascii=False),flush=True)
                assert g["x"]>=0 and g["y"]>=0 and g["x"]+g["w"]<=ww+1 and g["bottom"]<=g["panelBottom"]+.5 and g["bottom"]<=hh+1 and g["scroll"]<=g["client"]+1 and g["hit"] and g["font"]>=10,g
                assert len(panels)==3 and all(v["top"]>=0 and v["bottom"]<=hh+1 and v["left"]>=0 and v["right"]<=ww+1 and v["height"]>0 for v in panels),panels
                for o in [a,m,hold,stop,p.get_by_test_id("player-experience"),p.get_by_test_id("shop-toggle"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                    bb=o.bounding_box();assert bb and bb["x"]>=0 and bb["y"]>=0 and bb["x"]+bb["width"]<=ww+1 and bb["y"]+bb["height"]<=hh+1,bb
                    assert o.evaluate("e=>{const r=e.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!t&&(t===e||e.contains(t))}")
                adjacent=hero.evaluate("""e=>{const panel=e.getBoundingClientRect(),sel=['.hero-name','.hero-name-text','.hero-attack-cycle','.status-bar:not(.mana)','.status-bar.mana','.stat-line','.gold-line','.player-command-status'];return sel.map(k=>{const n=e.querySelector(k),r=n.getBoundingClientRect(),c=getComputedStyle(n);return {selector:k,top:r.top,bottom:r.bottom,left:r.left,right:r.right,width:r.width,height:r.height,panelTop:panel.top,panelBottom:panel.bottom,panelLeft:panel.left,panelRight:panel.right,visible:c.display!=='none'&&c.visibility!=='hidden'&&r.width>0&&r.height>0,scroll:n.scrollWidth,client:n.clientWidth}})}""")
                assert all(v["visible"] and v["top"]>=v["panelTop"]-.5 and v["bottom"]<=v["panelBottom"]+.5 and v["left"]>=v["panelLeft"]-.5 and v["right"]<=v["panelRight"]+.5 and v["scroll"]<=v["client"]+1 for v in adjacent),adjacent
                rows=[adjacent[i] for i in [0,3,4,5,6,7]]
                assert all(x["bottom"]<=y["top"]+.5 for x,y in zip(rows,rows[1:])),rows
                extra_geometry.append({"viewport":[ww,hh],**g,"adjacent":adjacent})
            print(json.dumps({"R83_EXTRA_GEOMETRY":extra_geometry,"smooth":smooth},ensure_ascii=False),flush=True)
            p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(140);check(mode,"engaged")
        q.tap();expect(banner).to_have_count(0)
        m.tap();expect(banner).to_contain_text("强制移动");check(mode,"engaged");m.tap();expect(banner).to_have_count(0)
        # Actual direct attack, then forced ground move, then Stop and Hold.
        pan(target["position"]["x"],target["position"]["y"]);assert visible(target["position"])
        p.mouse.click(*xy(target["position"]),button="right");check("attack")
        m.tap();expect(banner).to_contain_text("强制移动");check("attack");p.touchscreen.tap(*mapxy(900,1500));expect(banner).to_have_count(0);check("move")
        stop.tap();check("idle");hold.tap();check("hold","unengaged");stop.tap();check("idle")
        # Natural native death is reached in small actual simulator advances,
        # not injected state. Keep cap explicit and no seed search/replacement.
        death=False
        for _ in range(70):
            if not snap()["player"]["alive"]:death=True;break
            if snap()["status"]!="playing":break
            p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1)")
        if not snap()["player"]["alive"]:death=True
        assert death,"natural player death not reached in fixed route and 70-game-second cap"
        check("dead")
        # Same natural game, no state injection or synthetic terminal flag.
        p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1250)")
        p.wait_for_timeout(120);check("ended");expect(p.get_by_test_id("game-result")).to_be_visible()
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"mode":mode,"smooth":smooth,"baseline":baseline,"nativeAttackTarget":actual,"shotTick":shot["tick"],"heroPanel":geom,"states":actuals,"pendingUnchanged":True,"passiveTouchSafe":not baseline,"naturalDeath":death,"terminal":snap()["status"],"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for mode in ["hold","attackMove"]:scenario(b,args.url,w,h,mode,args.baseline,args.smooth)
        finally:b.close()

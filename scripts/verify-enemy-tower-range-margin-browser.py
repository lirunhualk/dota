"""R135 actual enemy tower own signed range margin, same fixed native route."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");threat=p.get_by_test_id("tower-inspection-threat");warning=p.get_by_test_id("tower-threat-alert");cue=p.get_by_test_id("tower-range-margin")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5 and p.evaluate("document.pointerLockElement===null")
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        own=next(r["id"] for t in snap()["scoreboard"] for r in t["rows"] if r["isPlayer"])
        tower=next(t for t in snap()["towerTactics"] if t["team"]=="ember" and t["position"]=={"x":2080,"y":815});tid=tower["id"]
        def mpoint(x,y):
            r=mm.bounding_box();pt=(r["x"]+math.floor(x/3200*r["width"]+.5),r["y"]+math.floor(y/2200*r["height"]+.5))
            assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt);return pt
        def hover():
            c=snap()["camera"];r=canvas.bounding_box();pt=(r["x"]+r["width"]/2+2080-c["x"],r["y"]+r["height"]/2+815-c["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt),(pt,c)
            p.mouse.move(pt[0]-3,pt[1]);p.mouse.move(*pt);expect(panel).to_have_attribute("data-target-id",tid);expect(panel).to_have_attribute("data-source","hover")
        def move(x,y):
            pt=mpoint(x,y)
            if w==390:
                p.get_by_test_id("move-target-toggle").tap();p.touchscreen.tap(*pt)
            else:p.mouse.click(*pt,button="right")
            assert snap()["order"]["type"]=="move";hover()
        def same(a,z):assert all(a[k]==z[k] for k in ("player","order","tick","timeScale","camera"))
        def row(label):
            hover();s=snap();t=s["inspection"]["towerThreat"];assert t["towerId"]==tid and t["centerRange"]==455
            margin=t["centerRange"]-t["centerDistance"];d=math.hypot(s["player"]["position"]["x"]-2080,s["player"]["position"]["y"]-815)
            assert abs(d-t["centerDistance"])<1e-7 and t["inRange"]==(margin>=0)
            assert s["player"]["alive"];expect(threat).to_contain_text("塔射程外" if margin<0 else "塔射程内" if not t["playerLocked"] else "敌塔已锁定你")
            old=threat.inner_text()
            if baseline:expect(cue).to_have_count(0);assert "边界" not in old
            else:
                expect(cue).to_have_text(("射程内·距边缘约 " if margin>=0 else "距射程边缘约 ") + str(math.ceil(abs(margin))))
            box=panel.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1
            assert panel.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
            for k in ["ability-Q","ability-W","ability-E","ability-R","move-target-toggle","attack-move-toggle","hold-position","stop-command","shop-toggle","recenter-hero"]:
                el=p.get_by_test_id(k);r=el.bounding_box();assert r
                assert el.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
                assert not(min(box["x"]+box["width"],r["x"]+r["width"])-max(box["x"],r["x"])>1 and min(box["y"]+box["height"],r["y"]+r["height"])-max(box["y"],r["y"])>1),(box,r)
            p.wait_for_timeout(180);same(s,snap())
            return {"label":label,"tick":s["tick"],"position":s["player"]["position"],"distance":d,"range":t["centerRange"],"margin":margin,"locked":t["playerLocked"],"inRange":t["inRange"],"text":old,"warning":warning.inner_text() if warning.is_visible() else None,"geometry":box}
        def seek(mode,max_steps):
            return p.evaluate("""([mode,limit,tid,own])=>{const t=window.__TRILANE_TEST__;let damage=null;for(let i=0;i<limit;i++){const s=t.snapshot(true),a=s.towerTactics.find(x=>x.id===tid),p=s.player,margin=455-Math.hypot(p.position.x-2080,p.position.y-815);if(!p.alive)throw Error('dead');if(mode==='near'&&margin<0&&margin>=-p.stats.moveSpeed/30-1e-5||mode==='inside'&&margin>=0||mode==='outside'&&margin<0||mode==='deep'&&margin>=35||mode==='damage'&&damage)return {tick:s.tick,margin,target:a.targetId,damage};const events=t.advanceSeconds(1/30,true);damage=events.find(e=>e.type==='damage'&&e.sourceId===tid&&e.targetId===own&&e.amount>0)||null;}return null}""",[mode,max_steps,tid,own])
        p.mouse.click(*mpoint(2080,815));p.wait_for_timeout(160);hover();rows=[row("initial outside")];assert rows[-1]["margin"]<0 and snap()["order"]=={"type":"idle"}
        move(2080,815);assert seek("near",450);rows.append(row("last outside"));assert -snap()["player"]["stats"]["moveSpeed"]/30-1e-5<=rows[-1]["margin"]<0
        assert seek("inside",3);rows.append(row("first inside"));assert rows[-1]["margin"]>=0 and rows[-1]["tick"]-rows[-2]["tick"]<=3
        assert seek("deep",20);rows.append(row("deeper inside"));assert rows[-1]["margin"]>=35
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"};hover()
        result=seek("damage",100);assert result and result["damage"] and result["target"]==own,result
        rows.append(row("actual lock and hit"));assert rows[-1]["locked"] and rows[-1]["warning"]=="敌塔已锁定你 · 注意撤退"
        move(1120,1000);assert seek("outside",100);rows.append(row("retreated outside"));assert rows[-1]["margin"]<0 and rows[-1]["warning"] is None
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"};hover();before=snap();p.mouse.click(*mpoint(400,400));p.wait_for_timeout(150);expect(panel).to_have_count(0);expect(cue).to_have_count(0)
        assert all(before[k]==snap()[k] for k in ("player","order","tick","timeScale"));p.get_by_test_id("recenter-hero").tap();assert all(before[k]==snap()[k] for k in ("player","order","tick","timeScale"))
        # Real direct order still shows old categorical panel, no extra range cue.
        p.mouse.click(*mpoint(2080,815));p.wait_for_timeout(150);hover()
        c=snap()["camera"];r=canvas.bounding_box();pt=(r["x"]+r["width"]/2+2080-c["x"],r["y"]+r["height"]/2+815-c["y"])
        p.mouse.click(*pt,button="right");assert snap()["order"]=={"type":"attack","targetId":tid}
        p.mouse.move(*mpoint(400,400));expect(panel).to_have_attribute("data-source","order");expect(cue).to_have_count(0)
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        assert not errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"tower":tid,"rows":rows,"actualTowerDamage":result["damage"],"nativeBoundaryCrossing":True,"clearOnPan":True,"controlsPreserved":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in SIZES:print("R135_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

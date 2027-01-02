"""Actual accepted ordinary move during published natural hostile meteor stun."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROUTE=json.loads((Path.cwd()/"scripts"/"r35-meteor-route.json").read_text())
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续");assert p.evaluate("document.pointerLockElement===null")
        mm=p.get_by_test_id("minimap");canvas=p.get_by_test_id("battle-canvas");command=p.get_by_test_id("player-command-status");cue=command.locator("strong");banner=p.get_by_test_id("targeting-status");stun=p.get_by_test_id("player-effect-stun");attack=p.get_by_test_id("player-attack-cycle")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def tick(n):
            old=snap()["tick"];assert old<=n;ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;return ev
        def stunremain(s):return max([v["remaining"] for v in s["player"]["statuses"] if v["type"]=="stun" and v["remaining"]>0],default=0)
        assert snap()["seed"]==ROUTE["seed"] and snap()["timeScale"]==.5
        box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
        for c in ROUTE["route"]:
            tick(c["tick"]);p.mouse.click(box["x"]+c["x"],box["y"]+c["y"],button="right");actual=snap()["order"];assert actual["type"]=="move"
            dest=actual["destination"];expectd=c["dest"];assert abs(dest["x"]-max(24,min(3176,expectd["x"])))<1e-5 and abs(dest["y"]-max(24,min(2176,expectd["y"])))<1e-5,(c,actual)
        obs=ROUTE["nativeObservation"];events=tick(obs["tick"]);cast=next(e for e in events if e["type"]=="cast" and e["tick"]==obs["tick"] and e["heroId"]==obs["event"]["heroId"] and e["slot"]=="R")
        assert cast["position"]==obs["event"]["position"] and snap()["player"]["position"]==obs["player"]["position"]
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
        impact=None;damage=None
        for _ in range(40):
            events=tick(snap()["tick"]+1)
            if any(e["type"]=="abilityImpact" and e["sourceId"]==cast["heroId"] and e["position"]==cast["position"] for e in events):
                impact=snap();own=next(r["id"] for t in impact["scoreboard"] for r in t["rows"] if r["isPlayer"]);damage=next(e["amount"] for e in events if e["type"]=="damage" and e["sourceId"]==cast["heroId"] and e["targetId"]==own);break
        assert impact and impact["tick"]==15341 and abs(damage-350.222)<1e-7 and impact["player"]["alive"] and abs(stunremain(impact)-1.2166666666666666)<1e-7
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(180)
        # Actual non-edge movement after resize; camera and game state are
        # not measured across a stale old physical cursor.
        p.mouse.move(w*.43,h*.44);p.wait_for_timeout(120);assert snap()["tick"]==impact["tick"] and snap()["player"]==impact["player"]
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        expect(stun).to_be_visible();expect(attack).to_have_attribute("data-status","stunned")
        expect(cue).to_have_text("待命")
        # Other native orders/aim retain their current rules during stun.
        p.get_by_test_id("hold-position").tap();assert snap()["order"]["type"]=="hold";expect(cue).to_have_text("原地防守")
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"};expect(cue).to_have_text("待命")
        n=snap();p.keyboard.press("q");expect(banner).to_have_count(0);assert snap()["player"]==n["player"] and snap()["order"]==n["order"]
        expect(p.get_by_test_id("ability-Q")).to_have_attribute("data-readiness","stunned")
        # Real move input at current viewport, no teleport or native mutation.
        box=mm.bounding_box();rx=math.floor(400/3200*box["width"]+.5);ry=math.floor(1800/2200*box["height"]+.5);xy=(box["x"]+rx,box["y"]+ry)
        assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy)
        if w==390:
            p.get_by_test_id("move-target-toggle").tap();expect(banner).to_be_visible();p.touchscreen.tap(*xy)
        elif w==1024:
            p.keyboard.press("m");expect(banner).to_be_visible();p.mouse.click(*xy)
        else:p.mouse.click(*xy,button="right")
        expect(banner).to_have_count(0);before=snap();order=before["order"];actual=order["destination"]
        assert order["type"]=="move" and abs(actual["x"]-rx*3200/box["width"])<1e-5 and abs(actual["y"]-ry*2200/box["height"])<1e-5,(order,xy,box)
        assert before["tick"]==impact["tick"] and before["player"]==impact["player"]
        expect(command).to_have_attribute("data-order","move");expect(command).to_have_attribute("data-phase","order")
        def readout(blocked):
            expect(cue).to_have_text("普通移动" if baseline or not blocked else "移动·眩晕")
            expect(command).to_have_attribute("aria-label","当前实际指令：普通移动" if baseline or not blocked else "当前实际指令：普通移动；眩晕中，暂不能移动")
            r=command.bounding_box();assert r and r["x"]>=0 and r["y"]>=0 and r["x"]+r["width"]<=w+1 and r["y"]+r["height"]<=h+1
            assert command.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
            for testid in ["ability-Q","ability-W","ability-E","ability-R","move-target-toggle","attack-move-toggle","hold-position","stop-command","shop-toggle","recenter-hero"]:
                el=p.get_by_test_id(testid);z=el.bounding_box();assert z
                assert not(min(r["x"]+r["width"],z["x"]+z["width"])-max(r["x"],z["x"])>1 and min(r["y"]+r["height"],z["y"]+z["height"])-max(r["y"],z["y"])>1),(r,z)
                assert el.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
            return r
        geom=readout(True);p.wait_for_timeout(550);afterwall=snap();assert before["tick"]==afterwall["tick"] and before["player"]==afterwall["player"] and before["order"]==afterwall["order"]
        rows=p.evaluate("""()=>{const t=window.__TRILANE_TEST__,r=[];for(let i=0;i<6;i++){t.advanceSeconds(1/30,true);r.push(t.snapshot())}return r}""")
        for row in rows:assert row["player"]["alive"] and stunremain(row)>0 and row["player"]["position"]==before["player"]["position"] and row["order"]==order
        readout(True)
        rows2=p.evaluate("""()=>{const t=window.__TRILANE_TEST__,r=[];for(let i=0;i<90;i++){t.advanceSeconds(1/30,true);const s=t.snapshot();r.push(s);if(!s.player.statuses.some(x=>x.type==='stun'&&x.remaining>0))break}return r}""")
        for row in rows2[:-1]:assert row["player"]["alive"] and stunremain(row)>0 and row["player"]["position"]==before["player"]["position"] and row["order"]==order
        end=rows2[-1];assert end["player"]["alive"] and stunremain(end)==0 and end["tick"]==15378 and end["order"]==order
        moved=math.hypot(end["player"]["position"]["x"]-before["player"]["position"]["x"],end["player"]["position"]["y"]-before["player"]["position"]["y"])
        assert moved>0 and moved<=end["player"]["stats"]["moveSpeed"]/30+1e-7 and math.hypot(end["player"]["position"]["x"]-actual["x"],end["player"]["position"]["y"]-actual["y"])<math.hypot(before["player"]["position"]["x"]-actual["x"],before["player"]["position"]["y"]-actual["y"])
        expect(stun).to_have_count(0);readout(False);assert snap()["timeScale"]==.5
        p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"};expect(cue).to_have_text("待命");assert not errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"actualStunTick":impact["tick"],"actualDamage":damage,"nativeStun":stunremain(impact),"actualMoveInput":"touch-M" if w==390 else "keyboard-M" if w==1024 else "right-click","nativeAcceptedDestination":actual,"whileStunnedFixedTicks":len(rows)+len(rows2)-1,"recoveredTick":end["tick"],"actualFirstMotion":moved,"sameNativeOrder":True,"displayedBlocked":not baseline,"cueGeometry":geom,"otherOrderAndAimControlsUnchanged":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print("R134_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

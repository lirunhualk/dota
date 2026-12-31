"""The first actual frozen OOS change through a real custom-seed game."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SEED=1999667289
SOURCE="hero-ember-2-7"
PRIMARY="hero-verdant-3-3"
ALTERNATIVE="hero-verdant-2-2"
def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("match-seed-toggle").tap();p.get_by_test_id("match-seed-input").fill(str(SEED))
        p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def hero(state,id):return next(x for x in state["aiTactics"] if x["id"]==id)
        def tick(n,events=False):
            old=snap()["tick"];assert old<=n
            out=p.evaluate("([n,events])=>window.__TRILANE_TEST__.advanceSeconds(n/30,events)",[n-old,events]);assert snap()["tick"]==n;return out
        assert snap()["seed"]==SEED and snap()["timeScale"]==.5 and snap()["order"]=={"type":"idle"}
        tick(13252);before=snap();assert before["order"]=={"type":"idle"}
        src,old,alt=[hero(before,x) for x in [SOURCE,PRIMARY,ALTERNATIVE]]
        assert all(x["alive"] for x in [src,old,alt])
        assert abs(src["health"]-904.2531928367989)<1e-7 and abs(old["health"]-841.376538922187)<1e-7 and abs(alt["health"]-21.291523919321534)<1e-7
        assert src["state"]=="fight" and src["order"]=={"type":"attack","targetId":ALTERNATIVE}
        mm=p.get_by_test_id("minimap");box=mm.bounding_box();x=(src["position"]["x"]+alt["position"]["x"])/2;y=(src["position"]["y"]+alt["position"]["y"])/2
        pt=(box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5))
        assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",pt)
        p.mouse.click(*pt);p.wait_for_timeout(160);view=snap();assert view["tick"]==13252 and view["order"]==before["order"] and view["player"]==before["player"]
        canvas=p.get_by_test_id("battle-canvas");canvasBox=canvas.bounding_box()
        for h0 in [src,old,alt]:
            pt=(canvasBox["x"]+canvasBox["width"]/2+h0["position"]["x"]-view["camera"]["x"],canvasBox["y"]+canvasBox["height"]/2+h0["position"]["y"]-view["camera"]["y"])
            assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",pt),pt
        events=tick(13253,True);after=snap();target=PRIMARY if baseline else ALTERNATIVE
        casts=[e for e in events if e["type"]=="cast" and e["heroId"]==SOURCE];assert len(casts)==1 and casts[0]["slot"]=="Q" and casts[0]["targetId"]==target,casts
        c=casts[0]
        damage=[e for e in events if e["type"]=="damage" and e["sourceId"]==SOURCE]
        assert len(damage)==1 and damage[0]["targetId"]==target and abs(damage[0]["amount"]-157.276)<1e-7,damage
        deaths=[e for e in events if e["type"]=="death" and e.get("killerId")==SOURCE]
        if baseline:
            assert not deaths and hero(after,ALTERNATIVE)["alive"] and abs(hero(after,PRIMARY)["health"]-684.180538922187)<1e-7
            assert not any(e["type"]=="levelUp" and e["heroId"]==SOURCE for e in events)
        else:
            assert len(deaths)==1 and deaths[0]["entityId"]==ALTERNATIVE and not hero(after,ALTERNATIVE)["alive"]
            assert hero(after,PRIMARY)["alive"] and abs(hero(after,PRIMARY)["health"]-841.4565389221871)<1e-7
            assert any(e["type"]=="levelUp" and e["heroId"]==SOURCE and e["level"]==8 for e in events)
        assert hero(after,SOURCE)["order"]=={"type":"attack","targetId":PRIMARY},"Q choice must not retarget ordinary attack"
        assert any(v["kind"]=="orb" and v["from"]==c["sourcePosition"] and v["to"]==c["position"] and v["settledHead"]==c["position"] for v in after["visuals"])
        assert any(v["kind"]=="impact" and v["to"]==c["position"] for v in after["visuals"])
        p.wait_for_timeout(250);assert snap()["tick"]==13253 and snap()["order"]=={"type":"idle"}
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"smooth":smooth,"baseline":baseline,"seed":SEED,"actualTick":13253,"source":SOURCE,"oldTarget":PRIMARY,"actualQTarget":target,"damage":damage[0]["amount"],"actualAlternateKill":not baseline,"unchangedOrdinaryOrder":True,"actualOrbAndImpactAligned":True,"playerIdleAndPaused":True},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        b.close()

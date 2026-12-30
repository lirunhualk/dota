"""Two natural match endings and actual native per-hero historical counters."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(b,url,w,h,baseline,smooth,reference):
    ctx=b.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();start=p.get_by_test_id("start-game");start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        result=p.get_by_test_id("game-result");contrib=p.get_by_test_id("match-contributions");mm=p.get_by_test_id("minimap")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def tick(n):
            old=snap()["tick"];assert old<=n
            p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30)",n-old);p.wait_for_timeout(150);assert snap()["tick"]==n
        def mapxy(x,y):
            box=mm.bounding_box();return (box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5))
        def fixed(s):return {k:s[k] for k in ["status","tick","time","timeScale","player","order","scoreboard"]}
        def no_live():
            expect(result).to_have_count(0);expect(contrib).to_have_count(0)
            p.get_by_test_id("scoreboard-toggle").tap();live=p.get_by_test_id("scoreboard-dialog");expect(live).to_be_visible()
            expect(live.locator("[data-hero-damage], [data-building-damage]")).to_have_count(0)
            p.get_by_test_id("scoreboard-close").tap();expect(live).to_have_count(0)
        def check_end(ref):
            expect(result).to_be_visible();p.wait_for_function("document.pointerLockElement===null")
            s=snap();assert s["status"]==ref["status"] and s["tick"]==ref["tick"] and abs(s["time"]-ref["time"])<1e-8,(s["status"],s["tick"],ref)
            actual={r["id"]:r for team in s["scoreboard"] for r in team["rows"]}
            assert set(actual)=={r["id"] for r in ref["rows"]} and len(actual)==10
            for row in ref["rows"]:
                native=actual[row["id"]];assert [native["kills"],native["deaths"],native["assists"]]==[row["k"],row["d"],row["a"]],(native,row)
            own=next(r for r in ref["rows"] if r["isPlayer"])
            assert result.locator(".result-stat").last.inner_text().splitlines()[0]==str(math.floor(own["building"]+.5))
            if baseline:expect(contrib).to_have_count(0)
            else:
                expect(contrib).to_be_visible();expect(contrib).to_contain_text("英雄伤害");expect(contrib).to_contain_text("建筑伤害");expect(contrib).to_contain_text("过量")
                rows=contrib.locator("[data-contribution-id]");assert rows.count()==10
                assert len(set(rows.evaluate_all("es=>es.map(e=>e.dataset.contributionId)")))==10
                for row in ref["rows"]:
                    el=contrib.locator(f'[data-contribution-id="{row["id"]}"]');assert el.count()==1
                    assert el.get_attribute("data-contribution-team")==row["team"]
                    assert abs(float(el.get_attribute("data-hero-damage"))-row["hero"])<1e-7
                    assert abs(float(el.get_attribute("data-building-damage"))-row["building"])<1e-7
                    expect(el.locator("[data-stat=hero-damage]")).to_have_text(str(math.floor(row["hero"]+.5)))
                    expect(el.locator("[data-stat=building-damage]")).to_have_text(str(math.floor(row["building"]+.5)))
                    expect(el).to_contain_text(f'{row["k"]}/{row["d"]}/{row["a"]}');expect(el).to_contain_text(row["name"])
                assert contrib.evaluate("e=>e.scrollWidth<=e.clientWidth+1"),"contribution horizontal overflow"
                assert result.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),"result horizontal overflow"
                rows.last.scroll_into_view_if_needed();box=rows.last.bounding_box();assert box and box["x"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]>=0 and box["y"]+box["height"]<=h+1
                assert fixed(snap())==fixed(s)
            return {"status":s["status"],"tick":s["tick"],"ownHeroDamage":own["hero"],"allHeroes":len(actual),"aiHeroDamage":sum(r["hero"] for r in ref["rows"] if not r["isPlayer"]),"aiBuildingDamage":sum(r["building"] for r in ref["rows"] if not r["isPlayer"])}
        no_live();tick(30);p.mouse.click(*mapxy(1460,1160),button="right");p.wait_for_timeout(150)
        d=snap()["order"]["destination"];assert abs(d["x"]-1458.8235294117646)<1e-6 and abs(d["y"]-1161.9718309859154)<1e-6
        tick(255);p.get_by_test_id("hold-position").tap();assert snap()["order"]["type"]=="hold";tick(351)
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(150)
        p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1800)");p.wait_for_timeout(200)
        r1=check_end(reference[0]);assert r1["ownHeroDamage"]>0
        restart=result.get_by_test_id("restart-game");restart.scroll_into_view_if_needed();restart.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.status==='playing'");pause.tap();expect(pause).to_contain_text("继续")
        no_live();assert snap()["tick"]<30 and snap()["timeScale"]==.5 and snap()["player"]["inventory"]==[]
        p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1800)");p.wait_for_timeout(200)
        r2=check_end(reference[1]);assert r2["ownHeroDamage"]==0
        back=result.get_by_role("button",name="返回选人");back.scroll_into_view_if_needed();back.tap()
        expect(p.get_by_role("heading",name="选择本局英雄")).to_be_visible();expect(result).to_have_count(0);expect(contrib).to_have_count(0)
        expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true" if smooth else "false")
        assert not errors,errors
        print(json.dumps({"w":w,"h":h,"smooth":smooth,"baseline":baseline,"postgameContributions":not baseline,"nativeEnds":[r1,r2],"noLiveExposure":True,"restartAndReturn":True},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--reference",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    reference=json.load(open(args.reference))
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth,reference)
        b.close()

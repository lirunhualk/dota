"""Actual replayability: reload repeats first match, in-session next differs."""
import argparse,json,hashlib,math
from playwright.sync_api import sync_playwright,expect
def scenario(browser,url,w,h,baseline,smooth):
    ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n
            e=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;return e
        start=p.get_by_test_id("start-game");quality=p.get_by_test_id("display-quality-menu");seed=p.get_by_test_id("match-seed-input");random=p.get_by_test_id("match-seed-random")
        toggle=p.get_by_test_id("match-seed-toggle");default=p.get_by_test_id("match-seed-default")
        def open_seed():
            if not seed.is_visible():toggle.tap()
            expect(seed).to_be_visible()
        def enter(expected=None):
            p.get_by_test_id("hero-ranger").tap()
            if smooth and quality.get_attribute("aria-pressed")!="true":quality.tap()
            expect(start).to_be_enabled();start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
            p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
            s=snap();assert s["status"]=="playing" and s["tick"]<=30 and s["timeScale"]==.5 and s["order"]=={"type":"idle"} and p.evaluate("document.pointerLockElement===null")
            if not baseline:assert s["seed"]==expected,(s["seed"],expected)
            return s
        def route():
            tick(30);mm=p.get_by_test_id("minimap");r=mm.bounding_box();assert r
            at=(r["x"]+math.floor(1460/3200*r["width"]+.5),r["y"]+math.floor(1160/2200*r["height"]+.5))
            p.mouse.click(*at,button="right");s=snap();assert s["order"]["type"]=="move";destination=s["order"]["destination"]
            events=tick(255);p.get_by_test_id("hold-position").tap();assert snap()["order"]["type"]=="hold"
            events+=tick(3600);s=snap();assert s["tick"]==3600 and s["status"]=="playing"
            assert len(events)>1000
            canonical={k:s[k] for k in ["tick","time","status","order","player","aiTactics","creepTactics","towerTactics","coreTactics","scoreboard"]}
            digest=lambda value:hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
            return {"eventCount":len(events),"events":digest(events),"state":digest(canonical),"destination":destination}
        def return_menu():
            p.get_by_role("button",name="打开操作说明").tap();d=p.get_by_role("dialog",name="战场操作");expect(d).to_be_visible()
            if not baseline:
                cue=p.get_by_test_id("match-seed-help");expect(cue).to_contain_text(str(snap()["seed"]))
            p.get_by_test_id("match-exit-request").tap();p.get_by_test_id("match-exit-confirm").tap();expect(p.get_by_test_id("main-menu")).to_be_visible()
            p.wait_for_function("window.__TRILANE_TEST__.snapshot()===null&&document.pointerLockElement===null")
        p.goto(url,wait_until="networkidle")
        if baseline:expect(seed).to_have_count(0);expect(random).to_have_count(0)
        elif (w,h)==(1368,912):
            for sw,sh in [(684,912),(760,768),(900,700),(1368,500),(1024,500),(390,550)]:
                p.set_viewport_size({"width":sw,"height":sh});p.wait_for_timeout(120)
                open_seed()
                for loc in [seed,random,default]:
                    loc.scroll_into_view_if_needed()
                    assert loc.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight+1&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button,input')===e}")
                random.tap();assert 1<=int(seed.input_value())<=4294967295
                default.tap();expect(seed).to_have_value("")
                assert p.evaluate("window.__TRILANE_TEST__.snapshot()===null")
                toggle.tap();expect(seed).to_have_count(0)
            p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160)
        enter(20260728);first=route();return_menu()
        enter(20260729);second=route();assert first["events"]!=second["events"] and first["state"]!=second["state"],(first,second)
        p.reload(wait_until="networkidle");enter(20260728);reload=route()
        assert first==reload,(first,reload)
        assert first["events"]=="653c6f5a7c2b07bd69bb0734d8df89fb38fa97b0db0d381193659cd08b4ff40b" and first["state"]=="e5df797264f02ef491d3afe3a61b7429f935f83d2e6aa50213a2305d7926b2d1" and second["events"]=="3b752df66dd3d14020975c676700c6885533aab4be1f45827169e808e3109f3b" and second["state"]=="b9dc7bca825c46b774a936c91d98196f8db71fc813cf4ab8b5f00e90ef662c16"
        if not baseline:
            return_menu();open_seed();expect(seed).to_have_value("")
            # Actual input of a fixed valid seed reproduces the first match
            # even though the page's normal serial now points to its next seed.
            seed.fill("20260728");enter(20260728);explicit=route();assert explicit==first,(explicit,first)
            return_menu();open_seed();expect(seed).to_have_value("")
            seed.fill("987654321");enter(987654321);custom=route();assert custom["events"]!=first["events"] and custom["state"]!=first["state"]
            return_menu();open_seed();seed.fill("987654321");enter(987654321);again=route();assert custom==again
            # Actual terminal result exposes the chosen immutable seed.
            p.evaluate("window.__TRILANE_TEST__.advanceSeconds(1200,true)")
            if snap()["status"]=="playing":p.evaluate("window.__TRILANE_TEST__.advanceSeconds(600,true)")
            assert snap()["status"] in ("victory","defeat") and snap()["seed"]==987654321
            result=p.get_by_test_id("game-result");expect(result).to_be_visible();expect(p.get_by_test_id("match-seed-result")).to_contain_text("987654321")
            result.get_by_role("button",name="返回选人").tap();expect(p.get_by_test_id("main-menu")).to_be_visible();open_seed();expect(seed).to_have_value("")
            for invalid in ["0","4294967296","-1","1.5","abc"]:
                seed.fill(invalid);expect(start).to_be_disabled();expect(p.get_by_test_id("match-seed-error")).to_be_visible();assert p.evaluate("window.__TRILANE_TEST__.snapshot()===null")
            seed.fill("4294967295");expect(start).to_be_enabled();default.tap();expect(seed).to_have_value("");expect(start).to_be_enabled()
            random.tap();sample=int(seed.input_value());assert 1<=sample<=4294967295;expect(start).to_be_enabled()
            assert p.evaluate("window.__TRILANE_TEST__.snapshot()===null")
            # Random selection is only a draft until the actual start gesture.
            enter(sample);assert snap()["seed"]==sample
            return_menu();open_seed();expect(seed).to_have_value("")
            enter(20260733);normal=route();assert normal["events"]!=first["events"]
        assert not errors,errors
        report={"viewport":[w,h],"smooth":smooth,"baseline":baseline,"first":first,"next":second,"reload":reload,"sameReplayAfterReload":True,"sessionNextDifferent":True}
        if not baseline:report.update({"explicitFirst":explicit,"custom":custom,"customRepeat":again,"randomSeed":sample,"serialAfterOverrides":20260733})
        print(json.dumps(report,ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,args.url,w,h,args.baseline,args.smooth)
        b.close()

"""Real natural-match core exposure and persistent topbar objective state."""
import argparse,json
from playwright.sync_api import sync_playwright,expect

TEAMS={"verdant":"苍翠军团","ember":"烬火军团"}
LANES={"top":"上","mid":"中","bottom":"下"}

def scenario(browser,url,width,height,baseline):
    page=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle")
        page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        refs={team:page.get_by_test_id(f"core-objective-{team}") for team in TEAMS}
        if baseline:
            for ref in refs.values():expect(ref).to_have_count(0)
        else:
            bar=page.locator(".topbar");barbox=bar.bounding_box();clock=page.get_by_test_id("scoreboard-toggle").bounding_box()
            assert barbox and clock
            for team,ref in refs.items():
                expect(ref).to_be_visible();expect(ref).to_have_attribute("data-status","shielded")
                expect(ref).to_contain_text("核心护盾");expect(ref).to_have_attribute("data-open-lanes","")
                box=ref.bounding_box();assert box
                assert barbox["x"]<=box["x"] and box["x"]+box["width"]<=barbox["x"]+barbox["width"]+1,(team,box,barbox)
                assert barbox["y"]<=box["y"] and box["y"]+box["height"]<=barbox["y"]+barbox["height"]+1,(team,box,barbox)
                assert box["x"]+box["width"]<=clock["x"]+1 or box["x"]>=clock["x"]+clock["width"]-1,(team,box,clock)
                assert ref.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        # No direct state writes: the existing bridge advances the actual AI,
        # movement, combat and tower death settlement, while the UI is paused.
        observed=set();found=None
        for _ in range(360):
            state=page.evaluate("()=>{window.__TRILANE_TEST__.advanceSeconds(5);return window.__TRILANE_TEST__.snapshot()}")
            page.wait_for_timeout(30)
            feed=page.locator(".event-feed").inner_text()
            for team,name in TEAMS.items():
                if f"{name}核心护盾已经解除" in feed:observed.add(team)
            if observed:
                found=state;break
            assert state["status"]=="playing",("match ended before core exposure evidence",state["time"],feed)
        assert observed and found,("no natural core exposure",state["time"],feed)
        if baseline:
            for ref in refs.values():expect(ref).to_have_count(0)
        else:
            for team in observed:
                ref=refs[team]
                expect(ref).to_have_attribute("data-status","exposed")
                lanes=ref.get_attribute("data-open-lanes").split(",")
                assert lanes and all(lane in LANES for lane in lanes),lanes
                expect(ref).to_contain_text("可攻·"+"".join(LANES[lane] for lane in lanes))
                assert "已破内塔" in ref.get_attribute("aria-label")
            # Camera-only minimap jump and normal pause do not erase a
            # persistent objective readout (unlike the transient event feed).
            mm=page.get_by_test_id("minimap");box=mm.bounding_box();assert box
            page.mouse.click(box["x"]+.8*box["width"],box["y"]+.2*box["height"])
            for team in observed:expect(refs[team]).to_have_attribute("data-status","exposed")
        assert not errors,errors
        return {"viewport":[width,height],"baseline":baseline,"time":found["time"],"actualCoreExposure":sorted(observed),"labels":{team:refs[team].inner_text() for team in TEAMS} if not baseline else {},"persistentReadout":not baseline,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            sizes=[(1368,912)] if a.baseline else [(1368,912),(1024,768),(390,844)]
            print(json.dumps({"chromium":b.version,"results":[scenario(b,a.url,w,h,a.baseline) for w,h in sizes]},ensure_ascii=False,indent=2))
        finally:b.close()
if __name__=="__main__":main()

"""Actual manual pause and resume while reading the battle help modal."""
import argparse,json
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,smooth,baseline):
    touch=w==390;keyboard=w==1024
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=touch)
    page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    def activate(locator):
        if touch:locator.tap()
        else:locator.click()
    def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
    def sample():return page.evaluate("()=>{const s=window.__TRILANE_TEST__.snapshot();return {wall:performance.now(),time:s.time,tick:s.tick,scale:s.timeScale,order:s.order,player:s.player}}")
    def live():
        a=sample();page.wait_for_timeout(1200);b=sample()
        ratio=(b["time"]-a["time"])*1000/(b["wall"]-a["wall"])
        assert a["scale"]==b["scale"]==.5 and b["tick"]>a["tick"] and .30<ratio<.70,(a,b,ratio)
        return ratio
    def frozen():
        a=sample();page.wait_for_timeout(650);b=sample()
        assert a["time"]==b["time"] and a["tick"]==b["tick"] and a["scale"]==b["scale"]==.5 and a["order"]==b["order"] and a["player"]==b["player"],(a,b)
        return a["tick"]
    def hit(locator):
        b=locator.bounding_box();assert b and b["width"]>0 and b["height"]>0,b
        x=b["x"]+b["width"]/2;y=b["y"]+b["height"]/2
        assert 0<x<w and 0<y<h,(x,y,w,h)
        return locator.evaluate("(e,p)=>{const t=document.elementFromPoint(...p);return !!t&&(t===e||e.contains(t))}",[x,y])
    try:
        print(json.dumps({"R81_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline}),flush=True)
        page.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            activate(page.get_by_test_id("display-quality-menu"))
            expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        activate(page.get_by_test_id("hero-ranger"));activate(page.get_by_test_id("start-game"))
        page.wait_for_function("window.__TRILANE_TEST__?.snapshot()?.status==='playing'")
        if not touch and page.evaluate("!!document.pointerLockElement"):
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        pause=page.get_by_test_id("pause-toggle")
        expect(pause).to_contain_text("暂停 P")
        helpbutton=page.get_by_role("button",name="打开操作说明",exact=True)
        dialog=page.get_by_role("dialog",name="战场操作")
        close=dialog.get_by_role("button",name="返回游戏 Esc")
        helper=page.get_by_test_id("help-match-pause")
        activate(helpbutton);expect(dialog).to_be_visible();expect(close).to_be_focused()
        page.wait_for_timeout(100)
        assert not hit(pause),"top pause unexpectedly clickable beneath modal"
        first=live()
        page.evaluate("""window.r81Events=[]; window.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='p')window.r81Events.push({trusted:e.isTrusted,prevented:e.defaultPrevented,key:e.key,target:e.target?.tagName})})""")
        page.keyboard.press("p");expect(pause).to_contain_text("暂停 P");second=live()
        ev=page.evaluate("window.r81Events");assert ev and all(e["trusted"] and not e["prevented"] for e in ev),ev
        assert snap()["status"]=="playing"
        if baseline:
            expect(helper).to_have_count(0)
            activate(close);expect(dialog).to_have_count(0);expect(pause).to_contain_text("暂停 P")
            # Parent's only reachable route pauses after leaving help.
            activate(pause);expect(pause).to_contain_text("继续 P");page.wait_for_timeout(100);tick=frozen()
            activate(helpbutton);expect(dialog).to_be_visible();tick2=frozen();assert tick2==tick
            activate(close);expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P")
            assert not errors,errors
            return {"viewport":[w,h],"smooth":smooth,"baseline":True,"helpLive":[first,second],"PTrustedIgnored":ev,"topPauseOccluded":True,"helpPauseAbsent":True,"existingPauseThenReopenTick":tick2,"pageErrors":errors}
        expect(helper).to_be_visible();expect(helper).to_have_attribute("aria-pressed","false");expect(helper).to_contain_text("暂停")
        assert hit(helper),"help pause button covered"
        if keyboard:
            expect(close).to_be_focused();page.keyboard.press("Tab");expect(helper).to_be_focused();page.keyboard.press("Enter")
        else:activate(helper)
        expect(helper).to_have_attribute("aria-pressed","true");expect(helper).to_contain_text("继续");expect(pause).to_contain_text("继续 P")
        page.wait_for_timeout(100);tick=frozen()
        # Closing preserves explicit pause, as does returning to the modal.
        activate(close);expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P");assert frozen()==tick
        activate(helpbutton);expect(dialog).to_be_visible();expect(close).to_be_focused()
        expect(helper).to_have_attribute("aria-pressed","true");assert frozen()==tick and hit(helper)
        if keyboard:
            page.keyboard.press("Tab");expect(helper).to_be_focused();page.keyboard.press("Enter")
        else:activate(helper)
        expect(helper).to_have_attribute("aria-pressed","false");expect(helper).to_contain_text("暂停");expect(pause).to_contain_text("暂停 P")
        resumed=live()
        activate(close);expect(dialog).to_have_count(0);after=live()
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":False,"input":"touch" if touch else "tab-enter" if keyboard else "mouse","helpLive":[first,second],"PTrustedIgnored":ev,"topPauseOccluded":True,"frozenTick":tick,"closeAndReopenPersisted":True,"resumeWhileHelpRatio":resumed,"afterCloseRatio":after,"pageErrors":errors}
    finally:ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(browser,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:browser.close()
if __name__=="__main__":main()

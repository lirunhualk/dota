"""Actual manual pause and purchase behavior inside the native shop modal."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,smooth,baseline):
    touch=w==390;keyboard=w==1024
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if smooth else 1,has_touch=touch)
    page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    def activate(loc):
        if touch:loc.tap()
        else:loc.click()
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
    def hit(loc):
        b=loc.bounding_box();assert b and b["width"]>0 and b["height"]>0,b
        x=b["x"]+b["width"]/2;y=b["y"]+b["height"]/2
        assert 0<x<w and 0<y<h,(x,y,w,h)
        return loc.evaluate("(e,p)=>{const t=document.elementFromPoint(...p);return !!t&&(t===e||e.contains(t))}",[x,y])
    def buy_tonic(paused):
        pot=page.get_by_test_id("buy-renewal_tonic");expect(pot).to_be_enabled()
        pot.scroll_into_view_if_needed();assert hit(pot)
        before=sample();activate(pot);after=sample()
        paid=before["player"]["gold"]-after["player"]["gold"]
        assert before["player"]["inventory"]==after["player"]["inventory"] and before["order"]==after["order"]
        if paused:assert paid==125 and before["tick"]==after["tick"]
        else:assert 125-math.ceil(3*(after["time"]-before["time"]))-1<=paid<=125,(before,after,paid)
        expect(page.locator(".toast")).to_contain_text("购入 再生药剂")
        return {"paid":paid,"tickDelta":after["tick"]-before["tick"],"inventoryCount":len(after["player"]["inventory"])}
    try:
        print(json.dumps({"R84_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline}),flush=True)
        page.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            activate(page.get_by_test_id("display-quality-menu"))
            expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        activate(page.get_by_test_id("hero-ranger"));activate(page.get_by_test_id("start-game"))
        page.wait_for_function("window.__TRILANE_TEST__?.snapshot()?.status==='playing'")
        if not touch and page.evaluate("!!document.pointerLockElement"):
            page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        pause=page.get_by_test_id("pause-toggle");shopbutton=page.get_by_test_id("shop-toggle")
        dialog=page.get_by_test_id("shop-dialog");close=dialog.get_by_role("button",name="关闭 B / Esc")
        helper=page.get_by_test_id("shop-match-pause")
        access=page.get_by_test_id("shop-access-state")
        expect(pause).to_contain_text("暂停 P")
        activate(shopbutton);expect(dialog).to_be_visible();expect(close).to_be_focused();expect(access).to_have_attribute("data-status","in-range")
        assert not hit(pause),"top pause unexpectedly clickable beneath shop"
        first=live()
        page.evaluate("""window.r84Events=[]; window.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='p')window.r84Events.push({trusted:e.isTrusted,prevented:e.defaultPrevented,key:e.key,target:e.target?.tagName})})""")
        page.keyboard.press("p");expect(pause).to_contain_text("暂停 P");second=live()
        ev=page.evaluate("window.r84Events");assert ev and all(e["trusted"] and not e["prevented"] for e in ev),ev
        liveBuy=buy_tonic(False)
        close.scroll_into_view_if_needed()
        if baseline:
            expect(helper).to_have_count(0)
            if touch:activate(close)
            else:page.keyboard.press("b")
            expect(dialog).to_have_count(0);expect(pause).to_contain_text("暂停 P")
            activate(pause);expect(pause).to_contain_text("继续 P");page.wait_for_timeout(100);tick=frozen()
            activate(shopbutton);expect(dialog).to_be_visible();assert frozen()==tick
            pausedBuy=buy_tonic(True);assert frozen()==tick
        else:
            expect(helper).to_be_visible();expect(helper).to_have_attribute("aria-pressed","false")
            helper.scroll_into_view_if_needed();assert hit(helper)
            if keyboard:
                page.keyboard.press("b");expect(dialog).to_have_count(0);expect(pause).to_contain_text("暂停 P")
                activate(shopbutton);expect(dialog).to_be_visible();expect(close).to_be_focused()
                page.keyboard.press("Tab");expect(helper).to_be_focused();page.keyboard.press("Enter")
            else:activate(helper)
            expect(helper).to_have_attribute("aria-pressed","true");expect(pause).to_contain_text("继续 P");page.wait_for_timeout(100);tick=frozen()
            pausedBuy=buy_tonic(True);assert frozen()==tick
            close.scroll_into_view_if_needed()
            if touch:activate(close)
            else:page.keyboard.press("b")
            expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P");assert frozen()==tick
            activate(shopbutton);expect(dialog).to_be_visible();expect(close).to_be_focused();expect(helper).to_have_attribute("aria-pressed","true");assert frozen()==tick
            if keyboard:page.keyboard.press("Tab");expect(helper).to_be_focused();page.keyboard.press("Enter")
            else:activate(helper)
            expect(helper).to_have_attribute("aria-pressed","false");expect(pause).to_contain_text("暂停 P");resume=live()
            activate(helper);expect(pause).to_contain_text("继续 P");page.wait_for_timeout(100);frozen()
        # Exact existing ordinary return from out-of-range, no purchase,
        # teleport or automatic resume. Real minimap command + native motion.
        close.scroll_into_view_if_needed();activate(close);expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P")
        mm=page.get_by_test_id("minimap").bounding_box();assert mm
        page.mouse.click(mm["x"]+mm["width"]*1000/3200,mm["y"]+mm["height"]*1500/2200,button="right")
        page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
        page.evaluate("window.__TRILANE_TEST__.advanceSeconds(8)");out=snap()
        assert out["player"]["alive"] and math.hypot(out["player"]["position"]["x"]-245,out["player"]["position"]["y"]-1970)>360
        activate(shopbutton);expect(dialog).to_be_visible();expect(access).to_have_attribute("data-status","out-of-range")
        expect(page.get_by_test_id("buy-renewal_tonic")).to_be_disabled()
        before=snap();ret=page.get_by_test_id("return-to-shop");ret.scroll_into_view_if_needed();assert hit(ret);activate(ret);expect(dialog).to_have_count(0)
        after=snap();assert after["order"]=={"type":"move","destination":{"x":245,"y":1970}} and before["player"]==after["player"] and before["tick"]==after["tick"]
        expect(pause).to_contain_text("继续 P");assert frozen()==after["tick"]
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"shopLive":[first,second],"PTrustedIgnored":ev,"topPauseOccluded":True,"liveBuy":liveBuy,"pausedBuy":pausedBuy,"frozenTick":tick,"returnPaused":True,"resumeInsideRatio":None if baseline else resume,"pageErrors":errors}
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

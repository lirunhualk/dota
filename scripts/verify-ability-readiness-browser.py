"""Real Guardian casts drain mana, cooldown clears, and fountain restores actual castability."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

COST={"Q":60,"W":75,"E":70,"R":125}
COOLDOWN={"Q":5,"W":10,"E":12,"R":32}
HOME={"x":245,"y":1970}

def scenario(browser,url,w,h,baseline):
    page=browser.new_page(viewport={"width":1368,"height":912});errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-guardian").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def advance(n):return page.evaluate("n=>{window.__TRILANE_TEST__.advanceSeconds(n);return window.__TRILANE_TEST__.snapshot()}",n)
        def tick(n):
            old=snap()["tick"];assert old<=n
            if old<n:advance((n-old)/30)
            assert snap()["tick"]==n
        def button(k):return page.get_by_test_id("ability-"+k)
        def cost(k):return page.get_by_test_id("ability-mana-cost-"+k)
        def reason(k):return page.get_by_test_id("ability-readiness-"+k)
        def check_ready(k):
            expect(button(k)).to_be_enabled()
            if baseline:expect(cost(k)).to_have_count(0)
            else:
                expect(button(k)).to_have_attribute("data-readiness","ready")
                expect(cost(k)).to_have_text(str(COST[k]))
                expect(cost(k)).to_be_visible()
                assert button(k).get_attribute("data-mana-shortage")=="0"
                cb=cost(k).bounding_box();kb=button(k).locator(".ability-key").bounding_box();bb=button(k).bounding_box()
                assert cb and kb and bb and cb["x"]>=kb["x"]+kb["width"] and cb["x"]+cb["width"]<=bb["x"]+bb["width"]+1,(cb,kb,bb)
                assert cost(k).evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
        def recenter():
            canvas.focus();page.keyboard.press("Space");page.wait_for_timeout(140)
        def cast(k):
            old=snap();check_ready(k)
            button(k).click()
            if k in ("Q","R"):
                expect(page.get_by_test_id("targeting-status")).to_be_visible()
                s=snap();p=s["player"]["position"];c=s["camera"];r=canvas.bounding_box()
                xy=(r["x"]+r["width"]/2+p["x"]+50-c["x"],r["y"]+r["height"]/2+p["y"]+20-c["y"])
                assert canvas.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",xy),(xy,p,c)
                page.mouse.move(*xy);page.wait_for_timeout(140)
                assert snap()["abilityAim"]["valid"],snap()["abilityAim"]
                page.mouse.click(*xy)
            page.wait_for_timeout(120)
            after=snap();assert abs(old["player"]["mana"]-after["player"]["mana"]-COST[k])<1e-8,(k,old["player"],after["player"])
            expect(button(k)).to_be_disabled();expect(button(k).locator(".cooldown-cover")).to_have_text(f"{COOLDOWN[k]:.1f}")
            if not baseline:
                expect(button(k)).to_have_attribute("data-readiness","cooldown")
                expect(cost(k)).to_have_text(str(COST[k]));expect(cost(k)).to_be_visible()
            return after
        page.mouse.move(550,410)
        tick(30);box=mm.bounding_box();assert (box["width"],box["height"])==(204,142)
        page.mouse.click(box["x"]+math.floor(700/3200*204+.5),box["y"]+math.floor(1600/2200*142+.5),button="right")
        assert snap()["order"]["type"]=="move"
        tick(150);s=snap();assert math.hypot(s["player"]["position"]["x"]-HOME["x"],s["player"]["position"]["y"]-HOME["y"])>360
        assert s["player"]["mana"]==330,s["player"]
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(120);recenter()
        for k in COST:check_ready(k)
        bounds={k:button(k).bounding_box() for k in COST}
        for k in COST:cast(k)
        dry=snap();assert dry["player"]["mana"]==0 and dry["tick"]==150
        # Native cooldown rolls down while the hero is outside the fountain;
        # Q is no longer cooling, yet 60 mana is genuinely unavailable.
        tick(306);s=snap();mana=s["player"]["mana"];assert 0<mana<60,mana
        expect(button("Q")).to_be_disabled();expect(button("Q").locator(".cooldown-cover")).to_have_count(0)
        if baseline:
            expect(cost("Q")).to_have_count(0);expect(reason("Q")).to_have_count(0)
            assert "法力不足" not in button("Q").inner_text() and "法力不足" not in button("Q").get_attribute("aria-label")
        else:
            expect(button("Q")).to_have_attribute("data-readiness","mana")
            expect(cost("Q")).to_have_text("60");expect(reason("Q")).to_have_text("缺"+str(math.ceil(60-mana))+"蓝")
            assert abs(float(button("Q").get_attribute("data-mana-shortage"))-(60-mana))<1e-7
            expect(reason("Q")).to_be_visible()
            assert reason("Q").evaluate("e=>getComputedStyle(e).pointerEvents==='none'&&e.scrollWidth<=e.clientWidth+1")
            assert button("Q").bounding_box()==bounds["Q"]
            # W/E/R still in cooldown even though they also lack mana; native
            # reason priority is not falsely replaced by a resource label.
            for k in ("W","E","R"):
                expect(button(k)).to_have_attribute("data-readiness","cooldown")
                expect(button(k).locator(".cooldown-cover")).to_have_text(f"{COOLDOWN[k]-5.2:.1f}")
        old=snap();canvas.focus();page.keyboard.press("q");page.wait_for_timeout(130)
        expect(page.locator(".toast")).to_contain_text("法力不足")
        expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        assert snap()["player"]["mana"]==old["player"]["mana"] and snap()["tick"]==old["tick"]
        page.get_by_test_id("shop-toggle").click();expect(page.get_by_test_id("return-to-shop")).to_be_visible()
        page.get_by_test_id("return-to-shop").click();expect(page.get_by_test_id("shop-dialog")).to_have_count(0)
        assert snap()["order"]=={"type":"move","destination":HOME}
        for _ in range(15):
            after=advance(1)
            if after["player"]["mana"]>=60:break
        assert after["player"]["mana"]>=60 and after["player"]["alive"],after["player"]
        recenter();check_ready("Q");regained=snap()["player"]["mana"];cast("Q")
        assert not errors,errors
        return {"viewport":[w,h],"baseline":baseline,"manaSpent":330,"manaAfterCooldown":mana,"nativeShortage":60-mana,
                "visibleManaReason":not baseline,"actualRejectedQ":True,"recoveredMana":regained,"actualRecoveredQCost":60,"unchangedButtonBounds":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                print(json.dumps(scenario(b,a.url,w,h,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

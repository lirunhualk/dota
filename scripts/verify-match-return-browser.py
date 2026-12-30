"""Actual confirmed exit-to-selection, default cancel and natural result paths."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        start=p.get_by_test_id("start-game");p.get_by_test_id("hero-ranger").tap();start.tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续")
        help_btn=p.get_by_role("button",name="打开操作说明");help_dialog=p.get_by_role("dialog",name="战场操作");back=p.get_by_role("button",name="返回游戏 Esc");request=p.get_by_test_id("match-exit-request");confirm=p.get_by_test_id("match-exit-confirm");cancel=p.get_by_test_id("match-exit-cancel");warning=p.get_by_test_id("match-exit-warning");result=p.get_by_test_id("game-result");canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def own(s):return next(r for x in s["scoreboard"] for r in x["rows"] if r["isPlayer"])
        def fixed(s):return {k:s[k] for k in ["status","tick","time","timeScale","player","order","scoreboard"]}
        def unchanged(s):assert fixed(snap())==fixed(s),(fixed(snap()),fixed(s));expect(pause).to_contain_text("继续")
        def native(seconds):
            old=snap()["tick"];p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n)",seconds);p.wait_for_timeout(170);return snap()["tick"]-old
        def fresh(class_name):
            p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
            s=snap();assert s["status"]=="playing" and s["tick"]<40 and s["timeScale"]==.5 and s["player"]["alive"]
            assert s["player"]["inventory"]==[] and s["player"]["statuses"]==[] and s["player"]["level"]==1 and s["player"]["xp"]==0 and s["player"]["xpToNext"]==180 and s["order"]=={"type":"idle"} and 650<=s["player"]["gold"]<=655,(s["player"],s["order"])
            assert own(s)["className"]==class_name and own(s)["kills"]==own(s)["deaths"]==own(s)["assists"]==0
            scale=1.35 if smooth else 1
            p.wait_for_function("scale=>{const e=document.querySelector('[data-testid=battle-canvas]');return e&&e.width===Math.round(e.getBoundingClientRect().width*scale)}",arg=scale)
            assert canvas.evaluate("e=>window.devicePixelRatio")==(2 if smooth else 1)
            return s
        def check_menu():
            expect(p.get_by_role("heading",name="选择本局英雄")).to_be_visible();expect(start).to_be_visible();expect(canvas).to_have_count(0);expect(result).to_have_count(0)
            p.wait_for_function("document.pointerLockElement===null && window.__TRILANE_TEST__?.snapshot()===null")
            expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true" if smooth else "false")
        def finish_naturally():
            assert snap()["status"]=="playing"
            native(1200)
            if snap()["status"]=="playing":native(600)
            s=snap();assert s["status"] in ["victory","defeat"] and s["time"]<=1800.1,s
            expect(result).to_be_visible();p.wait_for_function("document.pointerLockElement===null");return [s["status"],s["time"]]
        def check_warning():
            expect(warning).to_be_visible();expect(warning).to_contain_text("本局");expect(warning).to_contain_text("不会保留");expect(confirm).to_be_visible();expect(cancel).to_be_visible();expect(cancel).to_be_focused()
            for loc in [warning,confirm,cancel]:
                box=loc.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1,(box,w,h)
            for loc in [confirm,cancel]:
                assert loc.evaluate("e=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')===e}")
        initial=snap();assert own(initial)["className"]=="游侠"
        p.get_by_test_id("shop-toggle").tap();shop=p.get_by_test_id("shop-dialog");expect(shop).to_be_visible();blade=p.get_by_test_id("buy-ironwood_blade");expect(blade).to_be_enabled();blade.tap()
        assert snap()["player"]["inventory"]==["ironwood_blade"] and initial["player"]["gold"]-snap()["player"]["gold"]==420
        p.keyboard.press("Escape");expect(shop).to_have_count(0)
        p.get_by_test_id("move-target-toggle").tap();box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*.58,box["y"]+box["height"]*.5);assert snap()["order"]["type"]=="move"
        assert native(3)==90 and math.hypot(snap()["player"]["position"]["x"]-initial["player"]["position"]["x"],snap()["player"]["position"]["y"]-initial["player"]["position"]["y"])>300
        mana=snap()["player"]["mana"];p.get_by_test_id("ability-R").tap();p.wait_for_timeout(120);assert abs(mana-snap()["player"]["mana"]-110)<1e-7 and any(x["type"]=="attack-speed" for x in snap()["player"]["statuses"])
        pre=snap();help_btn.tap();expect(help_dialog).to_be_visible();unchanged(pre)
        if baseline:
            expect(request).to_have_count(0);expect(confirm).to_have_count(0);expect(help_dialog.get_by_role("button",name="返回选人")).to_have_count(0)
            back.tap();expect(help_dialog).to_have_count(0);unchanged(pre)
        else:
            expect(request).to_be_visible();expect(confirm).to_have_count(0)
            request.tap();check_warning();unchanged(pre)
            cancel.tap();expect(warning).to_have_count(0);unchanged(pre)
            # Real keyboard Enter opens the second step; Enter on default
            # Cancel cannot end the game. Esc likewise only cancels this step.
            request.focus();p.keyboard.press("Enter");check_warning();unchanged(pre);p.keyboard.press("Enter");expect(warning).to_have_count(0);unchanged(pre)
            request.focus();p.keyboard.press("Enter");check_warning();p.keyboard.press("Escape");expect(warning).to_have_count(0);expect(help_dialog).to_be_visible();unchanged(pre)
            # Closing Help with an open warning must not implicitly confirm,
            # and reopening has no stale confirmation state.
            request.tap();check_warning();back.tap();expect(help_dialog).to_have_count(0);unchanged(pre)
            help_btn.tap();expect(help_dialog).to_be_visible();expect(warning).to_have_count(0);back.tap();expect(help_dialog).to_have_count(0)
        # Actual original game continues after cancelling/closing.
        before=snap();pause.tap();expect(pause).to_contain_text("暂停");p.wait_for_timeout(850);pause.tap();expect(pause).to_contain_text("继续")
        after=snap();assert after["tick"]>before["tick"] and after["player"]["inventory"]==["ironwood_blade"] and after["order"]["type"]=="move"
        locked_confirm=False
        if not baseline:
            # The warning is not an implicit pause or a new match. Observe
            # real elapsed simulation while the player leaves it open, and
            # then cancel without losing the acquired inventory/order.
            pause.tap();expect(pause).to_contain_text("暂停")
            help_btn.tap();expect(help_dialog).to_be_visible();request.tap();check_warning()
            pending=snap();p.wait_for_timeout(850);still=snap()
            assert still["tick"]>pending["tick"] and still["status"]=="playing" and still["player"]["inventory"]==pending["player"]["inventory"]==["ironwood_blade"] and still["order"]==pending["order"]
            cancel.tap();expect(warning).to_have_count(0);back.tap();expect(help_dialog).to_have_count(0);pause.tap();expect(pause).to_contain_text("继续")
            # A changed prior match speed must not replace the default of
            # the next match; the independent display-quality choice stays.
            speed=p.get_by_test_id("speed-toggle")
            speed.tap();expect(speed).to_contain_text("×1")
            speed.tap();expect(speed).to_contain_text("×2");assert snap()["timeScale"]==2
            # On desktop size, real native lock and actual key activation
            # confirm and release it; other sizes use true touch confirmation.
            if w==1368:
                p.get_by_test_id("pointer-lock-toggle").click();p.wait_for_function("document.pointerLockElement!==null&&window.__TRILANE_TEST__.snapshot()?.pointerLocked")
                help_btn.focus();p.keyboard.press("Enter");expect(help_dialog).to_be_visible()
                assert p.evaluate("document.pointerLockElement!==null")
                prior=snap();request.focus();p.keyboard.press("Enter");check_warning();unchanged(prior)
                assert p.evaluate("document.pointerLockElement!==null")
                confirm.focus();p.keyboard.press("Enter");locked_confirm=True
            else:
                help_btn.tap();expect(help_dialog).to_be_visible();prior=snap();request.tap();check_warning();unchanged(prior);confirm.tap()
            check_menu()
            # Actual selection and clean fresh seed with distinct class.
            p.get_by_test_id("hero-arcanist").tap();start.tap();fresh("秘术师")
            pause.tap();expect(pause).to_contain_text("继续")
        # Preserve both original natural result paths rather than injecting
        # terminal state. The real new match is restarted, then returned.
        end1=finish_naturally();result.get_by_test_id("restart-game").tap();fresh("游侠" if baseline else "秘术师")
        pause.tap();expect(pause).to_contain_text("继续")
        end2=finish_naturally();result.get_by_role("button",name="返回选人").tap();check_menu()
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"smooth":smooth,"actualPurchase":420,"actualMoveTicks":90,"actualRSpend":110,"threeCancelPaths":not baseline,"liveWarningNotPauseOrReset":not baseline,"newMatchDefaultSpeed":True,"originalContinues":True,"lockConfirmedAndReleased":locked_confirm,"confirmedExitAndRechoose":not baseline,"naturalResults":[end1,end2],"originalResultRestartAndReturn":True,"qualityPreserved":True,"pageErrors":errors}),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.baseline,a.smooth)
        finally:b.close()

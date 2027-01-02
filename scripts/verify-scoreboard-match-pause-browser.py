"""Actual battle scoreboard manual pause accessibility; parent and new exact candidate."""
import argparse,json
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,baseline):
    touch=w==390;keyboard=w==1024
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=touch,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def act(l):l.tap() if touch else l.click()
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
    def sample():return p.evaluate("()=>{let s=window.__TRILANE_TEST__.snapshot();return {wall:performance.now(),tick:s.tick,time:s.time,scale:s.timeScale,order:s.order,player:s.player,camera:s.camera}}")
    def live():
        a=sample();p.wait_for_timeout(1200);v=sample();ratio=(v["time"]-a["time"])*1000/(v["wall"]-a["wall"])
        assert a["scale"]==v["scale"]==.5 and v["tick"]>a["tick"] and .30<ratio<.70,(a,v,ratio)
        return {"from":a["tick"],"to":v["tick"],"ratio":ratio}
    def frozen():
        a=sample();p.wait_for_timeout(650);v=sample();assert all(a[k]==v[k] for k in ["tick","time","scale","order","player","camera"]),(a,v)
        return a["tick"]
    def hit(l):
        r=l.bounding_box();assert r; x=r["x"]+r["width"]/2;y=r["y"]+r["height"]/2
        assert 0<x<w and 0<y<h,(x,y,r,w,h)
        return l.evaluate("(e,p)=>{let x=document.elementFromPoint(...p);return !!x&&(x===e||e.contains(x))}",[x,y])
    def compare():
        live=snap()["scoreboard"];expect(p.get_by_test_id("scoreboard-row")).to_have_count(10)
        for team in live:
            panel=p.get_by_test_id("scoreboard-"+team["team"])
            expect(panel.get_by_role("heading")).to_contain_text(f'击杀 {team["kills"]} · 存活 {team["alive"]}/5 · 防御塔 {team["towers"]}/6')
            for row in team["rows"]:
                expected=[row["name"]+" · "+row["className"]+("（你）" if row["isPlayer"] else ""),{"top":"上","mid":"中","bottom":"下"}[row["lane"]],str(row["level"]),f'{row["kills"]}/{row["deaths"]}/{row["assists"]}',str(row["lastHits"]),f'存活 {row["healthPercent"]}%' if row["alive"] else f'复活 {row["respawnSeconds"]}s']
                expect(panel.locator('[data-hero-id="'+row["id"]+'"] td')).to_have_text(expected,timeout=3000)
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:act(p.get_by_test_id("display-quality-menu"));expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        act(p.get_by_test_id("hero-ranger"));act(p.get_by_test_id("start-game"));p.wait_for_function("window.__TRILANE_TEST__?.snapshot()?.status==='playing'")
        if p.evaluate("!!document.pointerLockElement"):
            p.keyboard.press("Escape");p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        canvas=p.get_by_test_id("battle-canvas");pause=p.get_by_test_id("pause-toggle");button=p.get_by_test_id("scoreboard-toggle");dialog=p.get_by_role("dialog",name="对局战绩");close=p.get_by_test_id("scoreboard-close");helper=p.get_by_test_id("scoreboard-match-pause")
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        expect(pause).to_contain_text("暂停 P")
        def open_dialog():
            if keyboard:p.keyboard.press("t")
            else:act(button)
            expect(dialog).to_be_visible();expect(close).to_be_focused()
        open_dialog();expect(dialog).to_contain_text("比赛仍在继续");assert not hit(pause);expect(p.get_by_test_id("scoreboard-row")).to_have_count(10)
        first=live();p.evaluate("""window.r130Events=[];window.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='p')window.r130Events.push({trusted:e.isTrusted,prevented:e.defaultPrevented,key:e.key,target:e.target?.tagName})})""")
        p.keyboard.press("p");expect(pause).to_contain_text("暂停 P");second=live()
        ev=p.evaluate("window.r130Events");assert ev and all(e["trusted"] and not e["prevented"] for e in ev),ev
        if baseline:
            expect(helper).to_have_count(0);p.keyboard.press("Tab");expect(close).to_be_focused()
            p.keyboard.press("t");expect(dialog).to_have_count(0);expect(pause).to_contain_text("暂停 P")
            open_dialog();p.keyboard.press("Escape");expect(dialog).to_have_count(0);expect(pause).to_contain_text("暂停 P")
            open_dialog();act(close);expect(dialog).to_have_count(0)
            act(pause);expect(pause).to_contain_text("继续 P");tick=frozen();open_dialog();expect(dialog).to_contain_text("游戏已暂停");compare();assert frozen()==tick
            act(close);expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P")
            assert not errors,errors
            return {"viewport":[w,h],"smooth":smooth,"baseline":True,"live":[first,second],"trustedPIgnored":ev,"pauseCovered":True,"manualButtonAbsent":True,"allThreeCloseRoutes":True,"tenRowsExact":True,"existingExternalPauseTick":tick,"pageErrors":errors}
        expect(helper).to_be_visible();expect(helper).to_have_attribute("aria-pressed","false");assert hit(helper)
        # New actual 2-control sequential focus loop preserves Close first.
        p.keyboard.press("Tab");expect(helper).to_be_focused();p.keyboard.press("Tab");expect(close).to_be_focused();p.keyboard.press("Shift+Tab");expect(helper).to_be_focused()
        if keyboard:p.keyboard.press("Enter")
        else:act(helper)
        expect(helper).to_have_attribute("aria-pressed","true");expect(pause).to_contain_text("继续 P");expect(dialog).to_contain_text("游戏已暂停")
        p.wait_for_timeout(100);tick=frozen();compare()
        # Explicit pause persists through all existing close routes and reopen.
        for method in ("t","Escape","button"):
            if method=="button":act(close)
            else:p.keyboard.press(method)
            expect(dialog).to_have_count(0);expect(pause).to_contain_text("继续 P");assert frozen()==tick
            open_dialog();expect(helper).to_have_attribute("aria-pressed","true");assert frozen()==tick;compare()
        if keyboard:p.keyboard.press("Tab");expect(helper).to_be_focused();p.keyboard.press("Enter")
        else:act(helper)
        expect(helper).to_have_attribute("aria-pressed","false");expect(pause).to_contain_text("暂停 P");expect(dialog).to_contain_text("比赛仍在继续")
        resumed=live();act(close);expect(dialog).to_have_count(0);after=live();assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":False,"input":"touch" if touch else "tab-enter" if keyboard else "mouse","live":[first,second],"trustedPIgnored":ev,"pauseCovered":True,"pauseFrozenTick":tick,"allThreeCloseRoutesPersist":True,"tenRowsExact":True,"twoButtonTabLoop":True,"resumed":resumed,"afterClose":after,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:print("R130_RESULT "+json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

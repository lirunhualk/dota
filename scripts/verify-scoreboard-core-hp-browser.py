"""Real fixed native public core health and readable scoreboard numeric status."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844),(320,720)]
MAX_HP=6500
FIXTURE_TICK=26029
FIXTURE_HP={"verdant":6340.110025252542,"ember":4391.5423863640735}

def scenario(browser,url,size,smooth,baseline):
    w,h=size
    page=browser.new_page(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        print(json.dumps({"R127_STAGE":"start","viewport":[w,h],"smooth":smooth,"baseline":baseline}),flush=True)
        page.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:
            page.get_by_test_id("display-quality-menu").tap()
            expect(page.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        page.get_by_test_id("hero-ranger").tap();page.get_by_test_id("start-game").tap()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        page.get_by_test_id("pause-toggle").tap();expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def tick(n):
            old=snap()["tick"];assert old<=n,(old,n)
            # Use the real native engine, not a patched or synthetic game state.
            events=page.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n,(n,snap()["tick"]);page.wait_for_timeout(160)
            return events
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5
        assert page.evaluate("document.pointerLockElement===null")
        tick(30)
        page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(200)
        # Resize-only stale cursor edge pressure is a separately tracked parent
        # defect. For the HP comparison, use a real in-canvas pointer movement.
        point=(math.floor(w*.45),math.floor(h*.45))
        assert page.get_by_test_id("battle-canvas").evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",point)
        page.mouse.move(*point)
        page.wait_for_function("([x,y])=>{const c=window.__TRILANE_TEST__.snapshot().cursor;return !!c&&Math.abs(c.x-x)<2&&Math.abs(c.y-y)<2}",arg=point,timeout=4000)
        page.wait_for_timeout(200)
        stable=snap()["camera"];page.wait_for_timeout(250);assert snap()["camera"]==stable,(stable,snap()["camera"])
        canvas=page.get_by_test_id("battle-canvas")
        assert canvas.evaluate("(e,s)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*s))<=1",1.35 if smooth else 1)
        bar=page.locator(".topbar");clock=page.get_by_test_id("scoreboard-toggle")
        refs={team:page.get_by_test_id("core-objective-"+team) for team in ("verdant","ember")}
        def inside(inner,outer):
            return inner["x"]>=outer["x"]-1 and inner["y"]>=outer["y"]-1 and inner["x"]+inner["width"]<=outer["x"]+outer["width"]+1 and inner["y"]+inner["height"]<=outer["y"]+outer["height"]+1
        def overlaps(a,b):
            return min(a["x"]+a["width"],b["x"]+b["width"])-max(a["x"],b["x"])>1 and min(a["y"]+a["height"],b["y"]+b["height"])-max(a["y"],b["y"])>1
        def observe(expected):
            state=snap();assert state["timeScale"]==.5
            top=bar.bounding_box();cb=clock.bounding_box();assert top and cb
            assert inside(top,{"x":0,"y":0,"width":w,"height":h}) and inside(cb,top),(top,cb,w,h)
            quick=page.locator(".quick-controls button");assert quick.count()==6
            quick_boxes=[quick.nth(i).bounding_box() for i in range(quick.count())]
            assert all(b and inside(b,{"x":0,"y":0,"width":w,"height":h}) and not overlaps(cb,b) for b in quick_boxes),(cb,quick_boxes)
            for i in range(quick.count()):
                assert quick.nth(i).evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
            assert clock.evaluate("e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1")
            all_ui=[]
            for team,ref in refs.items():
                c=next(c for c in state["coreTactics"] if c["team"]==team)
                assert abs(c["health"]-expected[team])<1e-6 and c["alive"]
                expect(ref).to_be_visible();expect(ref).to_have_attribute("data-status","shielded" if c["shielded"] else "exposed")
                meter=ref.locator(".core-meter");label=ref.locator(".core-objective-label")
                expect(label).to_be_visible()
                assert label.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                ratio=100*c["health"]/MAX_HP
                actual=float(meter.locator("span").evaluate("e=>parseFloat(e.style.width)"))
                assert abs(actual-round(ratio,4))<1e-7,(actual,ratio)  # Chromium CSSOM serializes percent to 4 decimals
                data=meter.evaluate("e=>({display:getComputedStyle(e).display,height:e.getBoundingClientRect().height,width:e.getBoundingClientRect().width})")
                visible=meter.is_visible()
                assert visible,(team,data,baseline,w)
                rb=ref.bounding_box();lb=label.bounding_box();assert rb and lb and inside(rb,top) and not overlaps(rb,cb),(rb,top,cb)
                score=page.locator(".team-score."+team+" strong").bounding_box();assert score and not overlaps(rb,score),(rb,score)
                assert all(not overlaps(rb,b) and not overlaps(score,b) for b in quick_boxes),(rb,score,quick_boxes)
                if visible:
                    mb=meter.bounding_box();assert mb and data["height"]>=3 and data["width"]>=30 and inside(mb,rb) and not overlaps(mb,lb),(team,mb,rb,lb)
                    inner=meter.locator("span").bounding_box();assert inner and abs(inner["width"]/mb["width"]*100-ratio)<2.0,(inner,mb,ratio)
                else:
                    assert data["display"]=="none" and data["width"]==0
                all_ui.append({"team":team,"health":c["health"],"shielded":c["shielded"],"ratio":ratio,"visible":visible,"geometry":data,"objectiveBox":rb,"scoreBox":score})
            assert not overlaps(all_ui[0]["objectiveBox"],all_ui[1]["objectiveBox"])
            assert clock.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}")
            return all_ui
        def read_scoreboard(phase,expected,touch):
            canvas.focus()
            page.mouse.move(*point);page.wait_for_timeout(160)
            before=snap();page.wait_for_timeout(120);assert snap()["camera"]==before["camera"]
            if touch:clock.tap()
            else:page.keyboard.press("t")
            dialog=page.get_by_test_id("scoreboard-dialog")
            expect(dialog).to_be_visible();expect(page.get_by_test_id("scoreboard-row")).to_have_count(10)
            close=page.get_by_test_id("scoreboard-close");expect(close).to_be_focused()
            rows=[]
            def content_hit(loc):
                return loc.evaluate("""e=>{const r=e.getBoundingClientRect();const m=e.closest('.modal').getBoundingClientRect();const x=r.x+r.width/2,y=r.y+r.height/2;
                    return r.width>0&&r.height>0&&r.top>=m.top&&r.bottom<=m.bottom&&r.left>=m.left&&r.right<=m.right&&e.contains(document.elementFromPoint(x,y))}""")
            for team in ("verdant","ember"):
                panel=page.get_by_test_id("scoreboard-"+team)
                heading=panel.get_by_role("heading")
                native=next(t for t in before["scoreboard"] if t["team"]==team)
                expect(heading).to_contain_text(f'击杀 {native["kills"]} · 存活 {native["alive"]}/5 · 防御塔 {native["towers"]}/6')
                expect(panel.get_by_test_id("scoreboard-row")).to_have_count(5)
                core=page.get_by_test_id("scoreboard-core-"+team)
                text=heading.inner_text();ptext=panel.inner_text()
                native_text=f'核心生命 {math.ceil(expected[team])} / {MAX_HP}'
                if baseline:
                    expect(core).to_have_count(0)
                    assert native_text not in ptext and "核心生命" not in text, ptext
                    target=heading
                else:
                    expect(core).to_have_text(native_text)
                    target=core
                scrolled=0
                # Only an actual browser wheel scroll if the modal itself
                # clips the current target. Never force DOM scrollIntoView.
                for _ in range(8):
                    if content_hit(target):break
                    bb=dialog.bounding_box();assert bb
                    page.mouse.move(bb["x"]+bb["width"]*.75,bb["y"]+bb["height"]*.65)
                    page.mouse.wheel(0,135);page.wait_for_timeout(120);scrolled+=1
                assert content_hit(target),(phase,team,touch,target.bounding_box(),dialog.bounding_box())
                geo=target.evaluate("""e=>{const rect=n=>{const r=n.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]};const h=e.closest('.scoreboard-team').querySelector('h3'),t=e.closest('.scoreboard-team').querySelector('table');const m=e.closest('.modal');const ns=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),ranges=[];while(ns.nextNode()){const n=ns.currentNode;if(!n.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(n);for(const p of r.getClientRects())ranges.push([p.left,p.top,p.right,p.bottom])}return {target:rect(e),heading:rect(h),table:rect(t),modal:rect(m),ranges,font:parseFloat(getComputedStyle(e).fontSize),overflow:e.scrollWidth<=e.clientWidth+1}}""")
                assert geo["font"]>=13 and geo["overflow"],geo
                assert all(r[0]>=geo["modal"][0]-.2 and r[2]<=geo["modal"][2]+.2 and r[1]>=geo["modal"][1]-.2 and r[3]<=geo["modal"][3]+.2 for r in geo["ranges"]),geo
                assert geo["target"][3]<=geo["table"][1]+.2,geo
                rows.append({"team":team,"nativeHP":expected[team],"expected":native_text,"heading":text,"exactLabelPresent":not baseline,"geo":geo,"wheelScrolls":scrolled})
            # Return to the actual close button if it scrolled away.
            if touch:
                for _ in range(8):
                    if content_hit(close):break
                    bb=dialog.bounding_box();page.mouse.move(bb["x"]+bb["width"]*.75,bb["y"]+bb["height"]*.5);page.mouse.wheel(0,-160);page.wait_for_timeout(120)
                assert content_hit(close);close.tap()
            else:page.keyboard.press("t")
            expect(dialog).to_have_count(0);expect(canvas).to_be_focused()
            after=snap();assert all(after[k]==before[k] for k in ("tick","time","player","order","camera","timeScale","coreTactics"))
            return {"phase":phase,"touch":touch,"rows":rows,"sameState":True}
        initial=observe({"verdant":MAX_HP,"ember":MAX_HP})
        reads=[read_scoreboard("intact",{"verdant":MAX_HP,"ember":MAX_HP},touch) for touch in (True,False)]
        # Fixed native fixture: both exposed, actual settled damage.
        events=tick(FIXTURE_TICK)
        assert snap()["status"]=="playing" and snap()["order"]=={"type":"idle"}
        assert any(e["type"]=="damage" and e["targetId"]=="core-ember-24" and e["tick"]==FIXTURE_TICK and e["amount"]>0 for e in events)
        assert all(not c["shielded"] for c in snap()["coreTactics"])
        final=observe(FIXTURE_HP)
        reads.extend(read_scoreboard("damaged",FIXTURE_HP,touch) for touch in (True,False))
        page.wait_for_timeout(300);assert snap()["tick"]==FIXTURE_TICK
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"initial":initial,"damaged":final,"actualNativeDamageTick":FIXTURE_TICK,"reads":reads,"actualClockTap":True,"unchangedNativeState":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");p.add_argument("--smooth",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for size in SIZES:print("R127_RESULT "+json.dumps(scenario(b,a.url,size,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

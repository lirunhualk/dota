"""Real paused native tower-warning and pending aim layout, not simulated events."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(1368,912),(1024,768),(390,844),(320,720),(1368,500),(684,650)]
AIMS=[("Q","ability-Q"),("A","attack-move-toggle"),("M","move-target-toggle")]

def scenario(browser,url,size,smooth,baseline):
    w,h=size; touch=w<=600
    ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=touch,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def advance(n):return p.evaluate("n=>{window.__TRILANE_TEST__.advanceSeconds(n);return window.__TRILANE_TEST__.snapshot(true)}",n)
    def click(e):e.tap() if touch else e.click()
    def same(a,b):
        assert all(a[k]==b[k] for k in ("tick","time","player","order","camera","timeScale")),[k for k in ("tick","time","player","order","camera","timeScale") if a[k]!=b[k]]
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:click(p.get_by_test_id("display-quality-menu"))
        click(p.get_by_test_id("hero-ranger"));click(p.get_by_test_id("start-game"))
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        if not touch:
            p.wait_for_function("document.pointerLockElement!==null && window.__TRILANE_TEST__.snapshot().pointerLocked")
            p.keyboard.press("p");p.keyboard.press("Escape")
            p.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        else:click(p.get_by_test_id("pause-toggle"))
        expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap")
        assert canvas.evaluate("(e,d)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*d))<=1",1.35 if smooth else 1)
        warning=p.get_by_test_id("tower-threat-alert");expect(warning).to_have_count(0)
        box=mm.bounding_box();assert box
        # Existing ordinary M shortcut + actual map pointer sends a legal native move.
        click(p.get_by_test_id("move-target-toggle"))
        initial_aim=p.get_by_test_id("targeting-status");expect(initial_aim).to_be_visible()
        assert abs(initial_aim.bounding_box()["y"]-106)<.2
        point={"x":box["width"]*2080/3200,"y":box["height"]*815/2200}
        if touch:mm.tap(position=point)
        else:mm.click(position=point)
        s=snap();assert s["order"]["type"]=="move",s["order"]
        for _ in range(100):
            s=advance(.25)
            assert s["player"]["alive"],s["player"]
            p.wait_for_timeout(60)
            if warning.is_visible():break
        expect(warning).to_be_visible(timeout=3000)
        danger=snap(); nearby=[t for t in danger["towerTactics"] if t["team"]=="ember" and t["alive"] and math.hypot(t["position"]["x"]-danger["player"]["position"]["x"],t["position"]["y"]-danger["player"]["position"]["y"])<=t["attackRange"]+danger["player"]["stats"].get("radius",26)]
        assert nearby and any(t["targetId"]=="hero-verdant-1-1" for t in nearby),(danger["player"]["position"],danger["towerTactics"])
        if w==320:
            canvas.focus();p.keyboard.press("s")
        else:click(p.get_by_test_id("stop-command"))
        click(p.get_by_test_id("recenter-hero"))
        p.wait_for_timeout(150)
        expect(warning).to_be_visible()
        assert snap()["order"]["type"]=="idle"
        original_warning=warning.inner_text()
        assert original_warning=="敌塔已锁定你 · 注意撤退",original_warning
        # Real ordinary pointer on an interior canvas location. Touch starts
        # retain their native compatibility pointer; use a trusted neutral tap,
        # then ordinary real mouse move for actual hybrid inspection.
        x=round(w*.45);y=round(h*.40)
        assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",[x,y])
        p.mouse.move(x-6,y-8);p.mouse.move(x,y);p.wait_for_timeout(140)
        frozen=snap();assert frozen["timeScale"]==.5
        rows=[]
        for mode,testid in AIMS:
            click(p.get_by_test_id(testid))
            aim=p.get_by_test_id("targeting-status");expect(aim).to_be_visible()
            p.mouse.move(x-4,y-5);p.mouse.move(x,y);p.wait_for_timeout(180)
            same(frozen,snap());assert warning.inner_text()==original_warning
            geometry=p.evaluate("""()=>{const aim=document.querySelector('[data-testid=targeting-status]'), danger=document.querySelector('[data-testid=tower-threat-alert]'),canvas=document.querySelector('[data-testid=battle-canvas]');
              const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};
              const rectRange=r=>({x:r.x,y:r.y,width:r.width,height:r.height});
              const tree=document.createTreeWalker(danger,NodeFilter.SHOW_TEXT);let ranges=[];while(tree.nextNode()){const r=document.createRange();r.selectNodeContents(tree.currentNode);ranges.push(...Array.from(r.getClientRects(),rectRange))}
              const a=rect(aim),d=rect(danger),overlap=(a,b)=>Math.max(0,Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y));
              const hit=[a,d].map(r=>document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===canvas);
              const controls=Array.from(document.querySelectorAll('.quick-controls button,.ability-row button,.command-hint button,.shop-button')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0}).map(e=>{const r=rect(e);return {id:e.dataset.testid||e.textContent,hit:e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)),overlap:overlap(a,r)+overlap(d,r)}});
              return {aim:a,danger:d,text:ranges,intersection:overlap(a,d),dangerTextOverlap:ranges.reduce((s,r)=>s+overlap(a,r),0),aimStyle:{z:getComputedStyle(aim).zIndex,bg:getComputedStyle(aim).backgroundColor,pointer:getComputedStyle(aim).pointerEvents},dangerStyle:{z:getComputedStyle(danger).zIndex,pointer:getComputedStyle(danger).pointerEvents},hit,controls}
            }""")
            print(json.dumps({"R92_GEOMETRY":True,"viewport":size,"smooth":smooth,"baseline":baseline,"mode":mode,"warning":original_warning,"aim":aim.inner_text(),"nativeTick":frozen["tick"],"tower":nearby[0]["id"],"target":nearby[0]["targetId"],"geometry":geometry},ensure_ascii=False),flush=True)
            assert geometry["aimStyle"]["pointer"]==geometry["dangerStyle"]["pointer"]=="none"
            assert all(geometry["hit"]),geometry["hit"]
            missed={c["id"] for c in geometry["controls"] if not c["hit"]}
            assert missed==({"stop-command","ability-R"} if baseline and w==320 else set()),geometry["controls"]
            if baseline:
                if 601<=w<=1200:assert geometry["dangerTextOverlap"]>100,geometry
                else:assert geometry["intersection"]<1,geometry
            else:
                assert geometry["intersection"]<1 and geometry["dangerTextOverlap"]<1,geometry
                assert all(c["overlap"]<1 for c in geometry["controls"]),geometry["controls"]
                for key in ("aim","danger"):
                    r=geometry[key];assert r["x"]>=-.2 and r["y"]>=-.2 and r["x"]+r["width"]<=w+.2 and r["y"]+r["height"]<=h+.2,(key,r)
            if not touch:
                d=geometry["danger"];p.mouse.click(d["x"]+d["width"]/2,d["y"]+d["height"]/2,button="right")
            else:click(p.get_by_test_id(testid))
            expect(aim).to_have_count(0)
            same(frozen,snap());rows.append({"mode":mode,"textOverlap":geometry["dangerTextOverlap"],"intersection":geometry["intersection"]})
        assert not errors,errors
        print(json.dumps({"R92_RESULT":True,"viewport":size,"smooth":smooth,"baseline":baseline,"rows":rows,"errors":errors}),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--extra-only",action="store_true");ap.add_argument("--quality",choices=["crisp","smooth","both"],default="both");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for smooth in ([False,True] if a.quality=="both" else [a.quality=="smooth"]):
                for size in SIZES:
                    if not a.extra_only or size in SIZES[3:]:scenario(b,a.url,size,smooth,a.baseline)
        finally:b.close()

"""Actual extreme-width HUD control hit testing and native touch commands."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

SIZES=[(320,720),(320,500),(360,640),(390,844),(600,650),(684,650),(1368,500)]
IDS=["ability-Q","ability-W","ability-E","ability-R","attack-move-toggle","move-target-toggle","hold-position","stop-command","shop-toggle","pause-toggle","speed-toggle","pointer-lock-toggle","recenter-hero","focus-attack-target"]

def scenario(browser,url,size,smooth,baseline):
    w,h=size
    ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
    def loc(id):return p.get_by_test_id(id)
    def close_shop():
        if loc("shop-dialog").is_visible():loc("shop-dialog").get_by_role("button",name="关闭 B / Esc").tap()
        expect(loc("shop-dialog")).to_have_count(0)
    def native_tap(id):
        e=loc(id);b=e.bounding_box();assert b
        x=b["x"]+b["width"]/2;y=b["y"]+b["height"]/2
        if baseline and not (0<x<w and 0<y<h):
            # A physically out-of-viewport centre cannot receive any real
            # touch. Test the centre of its remaining visible fragment.
            raw=(x,y);left=max(0,b["x"]);right=min(w,b["x"]+b["width"]);top=max(0,b["y"]);bottom=min(h,b["y"]+b["height"])
            assert right>left and bottom>top,(id,b)
            x=(left+right)/2;y=(top+bottom)/2
            print(json.dumps({"R93_VISIBLE_FRAG_TAP":True,"id":id,"originalCenter":raw,"actualPhysicalPoint":[x,y],"view":size,"smooth":smooth},ensure_ascii=False),flush=True)
        assert 0<x<w and 0<y<h,(id,b)
        p.evaluate("window.r93Events=[]")
        p.touchscreen.tap(x,y);p.wait_for_timeout(150)
        return p.evaluate("window.r93Events")
    def tap_hit(id):
        events=native_tap(id);assert any(e["trusted"] and e["type"]=="pointerdown" and e["target"]==id for e in events),(id,events)
    def same_tick(before,after):
        assert before["tick"]==after["tick"] and before["time"]==after["time"]
        assert before["timeScale"]==after["timeScale"]==.5
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:loc("display-quality-menu").tap();expect(loc("display-quality-menu")).to_have_attribute("aria-pressed","true")
        loc("hero-ranger").tap();loc("start-game").tap()
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        assert p.evaluate("document.pointerLockElement===null")
        loc("pause-toggle").tap();expect(loc("pause-toggle")).to_contain_text("继续")
        canvas=loc("battle-canvas")
        assert canvas.evaluate("(e,d)=>Math.abs(e.width-Math.round(e.getBoundingClientRect().width*d))<=1",1.35 if smooth else 1)
        p.evaluate("""()=>{window.r93Events=[];for(const type of ['pointerdown','pointerup','click'])window.addEventListener(type,e=>window.r93Events.push({type,trusted:e.isTrusted,target:e.target?.closest?.('button,canvas')?.dataset?.testid??e.target?.tagName,pointer:e.pointerType??null,x:e.clientX,y:e.clientY}),true)}""")
        geo=p.evaluate("""()=>{const panel=document.querySelector('.action-panel'),inv=document.querySelector('.inventory-panel'),row=document.querySelector('.ability-row'),command=document.querySelector('.command-hint'),hud=document.querySelector('.hud-bottom');
          const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};
          const overlap=(a,b)=>Math.max(0,Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y));
          const ir=rect(inv),ar=rect(panel);
          const rangeRects=e=>{const walker=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),out=[];while(walker.nextNode()){if(!walker.currentNode.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(walker.currentNode);out.push(...Array.from(r.getClientRects(),r=>({x:r.x,y:r.y,width:r.width,height:r.height})));}return out;};
          const controls=Array.from(document.querySelectorAll('.quick-controls button,.ability-row button,.command-hint button,.shop-button')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0}).map(e=>{const r=rect(e);const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {id:e.dataset.testid||e.textContent,rect:r,hit:e.contains(top),top:top?.closest('button')?.dataset?.testid??top?.closest('section')?.className??top?.tagName,inventoryOverlap:e.closest('.action-panel')?overlap(ir,r):0,actionOutside:e.closest('.action-panel')?r.width*r.height-overlap(ar,r):0,commandTextOutside:e.closest('.command-hint')?rangeRects(e).reduce((s,t)=>s+t.width*t.height-overlap(r,t),0):0,keyManaOverlap:e.closest('.ability-row')?overlap(rect(e.querySelector('.ability-key')),rect(e.querySelector('.ability-mana-cost'))):0}});
          return {hud:rect(hud),action:ar,inventory:ir,ability:rect(row),command:rect(command),abilityTracks:getComputedStyle(row).gridTemplateColumns,actionTracks:getComputedStyle(panel).gridTemplateColumns,controls}
        }""")
        print(json.dumps({"R93_GEOMETRY":True,"viewport":size,"smooth":smooth,"baseline":baseline,"geometry":geo},ensure_ascii=False),flush=True)
        missed={c["id"] for c in geo["controls"] if not c["hit"]}
        assert all(i in {c["id"] for c in geo["controls"]} for i in IDS)
        if not baseline:
            assert not missed,missed
            for c in geo["controls"]:
                assert c["inventoryOverlap"]<1 and c["actionOutside"]<1,c
                assert c["commandTextOutside"]<1 and c["keyManaOverlap"]<1,c
                if c["id"] in IDS[:8] and w<=420:
                    assert c["rect"]["width"]>=37.9 and c["rect"]["height"]>=(61.9 if c["id"].startswith("ability-") else 33.9),c
                r=c["rect"];assert r["x"]>=-.2 and r["y"]>=-.2 and r["x"]+r["width"]<=w+.2 and r["y"]+r["height"]<=h+.2,c
        mm=loc("minimap")
        # Same native M order before the raw real S tap. Actual destination
        # selected using the existing map control, not injected state.
        tap_hit("move-target-toggle");expect(loc("targeting-status")).to_contain_text("强制移动")
        b=mm.bounding_box();assert b
        p.touchscreen.tap(b["x"]+b["width"]*.64,b["y"]+b["height"]*.36)
        p.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
        move=snap();s_events=native_tap("stop-command");s_after=snap()
        same_tick(move,s_after);s_shop=loc("shop-dialog").is_visible()
        s_stopped=s_after["order"]=={"type":"idle"}
        close_shop()
        # Return to native idle after the frozen S observation, via actual keyboard.
        if not s_stopped:canvas.focus();p.keyboard.press("s");assert snap()["order"]=={"type":"idle"}
        before=snap();r_events=native_tap("ability-R");after=snap();same_tick(before,after)
        spent=before["player"]["mana"]-after["player"]["mana"]
        buff=any(e["type"]=="attack-speed" and e["remaining"]>0 for e in after["player"]["statuses"])
        r_shop=loc("shop-dialog").is_visible();close_shop()
        print(json.dumps({"R93_NATIVE":True,"viewport":size,"smooth":smooth,"baseline":baseline,"missed":sorted(missed),"beforeS":move["order"],"afterS":s_after["order"],"SStopped":s_stopped,"SShop":s_shop,"SInput":s_events,"RMana":spent,"RBuff":buff,"RShop":r_shop,"RInput":r_events},ensure_ascii=False),flush=True)
        if baseline:
            if w==320:
                assert missed=={"stop-command","ability-R"} and not s_stopped and spent==0 and not buff and r_shop,(missed,s_events,r_events)
            elif w==360:
                assert missed=={"ability-R"} and s_stopped and spent==0 and not buff and r_shop,(missed,s_events,r_events)
            else:
                assert not missed and s_stopped and spent==110 and buff and not r_shop,(missed,s_events,r_events)
                if w==390:assert next(c for c in geo["controls"] if c["id"]=="ability-R")["inventoryOverlap"]>1000
        else:
            assert s_stopped and not s_shop and abs(spent-110)<1e-8 and buff and not r_shop,(s_events,r_events,spent)
            assert any(e["trusted"] and e["type"]=="pointerdown" and e["target"]=="stop-command" for e in s_events)
            assert any(e["trusted"] and e["type"]=="pointerdown" and e["target"]=="ability-R" for e in r_events)
            expect(loc("ability-R")).to_have_attribute("data-readiness","cooldown")
        # The original passive data and shop remain actually accessible.
        tap_hit("shop-toggle");expect(loc("shop-dialog")).to_be_visible()
        expect(loc("shop-owned-inventory")).to_be_visible()
        shop_before=snap();assert loc("buy-renewal_tonic").is_enabled()
        # No accidental purchase from overlapping S/R; deliberately open
        # and close the shop without changing resources or inventory.
        close_shop();same_tick(shop_before,snap())
        assert snap()["player"]==shop_before["player"]
        if not baseline:
            for id in ["ability-Q","ability-W","ability-E","attack-move-toggle","move-target-toggle"]:
                pre=snap();tap_hit(id);expect(loc("targeting-status")).to_be_visible();tap_hit(id);expect(loc("targeting-status")).to_have_count(0)
                same_tick(pre,snap());assert snap()["player"]==pre["player"] and snap()["order"]==pre["order"]
            tap_hit("hold-position");assert snap()["order"]["type"]=="hold"
            tap_hit("stop-command");assert snap()["order"]=={"type":"idle"}
        assert not errors,errors
        print(json.dumps({"R93_RESULT":True,"viewport":size,"smooth":smooth,"baseline":baseline,"missed":sorted(missed),"SStopped":s_stopped,"RMana":spent,"RBuff":buff,"shopAccessible":True,"errors":errors}),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--quality",choices=["crisp","smooth","both"],default="both");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for smooth in ([False,True] if a.quality=="both" else [a.quality=="smooth"]):
                for size in SIZES:scenario(b,a.url,size,smooth,a.baseline)
        finally:b.close()

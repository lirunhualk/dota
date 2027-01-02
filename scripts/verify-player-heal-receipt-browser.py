"""R140 real own settled healing, fixed route and genuine purchase/attack controls."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(390,844)]
OWN="hero-verdant-1-1"
def close(a,b,tol=1e-7): assert abs(a-b)<=tol,(a,b)
def scenario(browser,url,w,h,smooth,purchased,baseline,treatment):
    ctx=browser.new_context(viewport={"width":1368,"height":912},has_touch=True,device_scale_factor=2 if smooth else 1)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap()
        p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap()
        expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def tick(n):
            old=snap()["tick"];assert old<=n,(old,n)
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old)
            assert snap()["tick"]==n;return ev
        assert snap()["seed"]==20260728 and snap()["timeScale"]==.5 and not snap()["pointerLocked"]
        def shopopen():p.get_by_test_id("shop-toggle").tap();expect(p.get_by_test_id("shop-dialog")).to_be_visible()
        def shopclose():p.get_by_test_id("shop-dialog").get_by_role("button",name="关闭 B / Esc").tap();expect(p.get_by_test_id("shop-dialog")).to_have_count(0)
        def buy(id):
            el=p.get_by_test_id("buy-"+id);expect(el).to_be_enabled();el.tap()
        fullcontrol=None
        if not purchased:
            tick(30);shopopen();s=snap();assert s["player"]["health"]==s["player"]["stats"]["maxHealth"]==660
            buy("renewal_tonic");z=snap();assert z["player"]["health"]==660 and s["player"]["gold"]-z["player"]["gold"]==125 and z["player"]["inventory"]==[] and z["tick"]==30
            expect(p.get_by_test_id("player-last-heal")).to_have_count(0)
            fullcontrol={"tick":30,"healthBefore":660,"healthAfter":660,"paid":125,"noPositiveCue":True}
            shopclose()
        tick(1101)
        if purchased:
            shopopen();s=snap();assert s["player"]["gold"]==760 and s["player"]["stats"]["lifeSteal"]==0
            buy("blood_fang");z=snap();assert z["player"]["gold"]==0 and z["player"]["inventory"]==["blood_fang"] and z["tick"]==1101
            close(z["player"]["stats"]["lifeSteal"],.12);close(z["player"]["stats"]["attackDamage"]-s["player"]["stats"]["attackDamage"],12);shopclose()
        else:assert snap()["player"]["stats"]["lifeSteal"]==0 and snap()["player"]["inventory"]==[]
        mm=p.get_by_test_id("minimap");b=mm.bounding_box();assert b and (b["width"],b["height"])==(204,142)
        xy=(b["x"]+93,b["y"]+75);assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy)
        p.mouse.click(*xy,button="right");s=snap();assert s["order"]["type"]=="move";close(s["order"]["destination"]["x"],93/204*3200);close(s["order"]["destination"]["y"],75/142*2200)
        tick(1356)
        assert snap()["player"]["alive"] and snap()["player"]["health"]<snap()["player"]["stats"]["maxHealth"];close(snap()["player"]["health"],246.49972451790663)
        p.set_viewport_size({"width":w,"height":h});p.get_by_test_id("recenter-hero").tap();p.get_by_test_id("hold-position").tap();assert snap()["order"]=={"type":"hold"}
        cv=p.get_by_test_id("battle-canvas")
        assert cv.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        p.evaluate("""()=>{window.r140Text=[];const old=CanvasRenderingContext2D.prototype.fillText;CanvasRenderingContext2D.prototype.fillText=function(s,x,y,...a){if(this.canvas.dataset.testid==='battle-canvas'&&this.font.includes('800 16px')){window.r140Text.push({s:String(s),x,y,c:String(this.fillStyle)});if(window.r140Text.length>300)window.r140Text.shift()}return old.call(this,s,x,y,...a)}}""")
        pre=snap();events=tick(1357);post=snap()
        attacks=[e for e in events if e["type"]=="attack" and e["sourceId"]==OWN]
        damage=[e for e in events if e["type"]=="damage" and e["sourceId"]==OWN]
        received=[e for e in events if e["type"]=="damage" and e["targetId"]==OWN]
        heals=[e for e in events if e["type"]=="heal" and e["targetId"]==OWN]
        assert len(attacks)==len(damage)==1 and attacks[0]["targetId"]==damage[0]["targetId"]=="creep-ember-mid-ranged-70" and not received
        print("R140_ORDER_DIAGNOSTIC "+json.dumps({"viewport":[w,h],"smooth":smooth,"purchase":purchased,"pre":{"tick":pre["tick"],"order":pre["order"],"player":pre["player"]},"post":{"tick":post["tick"],"order":post["order"],"player":post["player"]},"attack":attacks,"damage":damage,"heals":heals},ensure_ascii=False),flush=True)
        assert attacks[0]["tick"]==damage[0]["tick"]==1357 and post["player"]["alive"] and pre["order"]=={"type":"hold"} and post["order"]=={"type":"hold","targetId":"creep-ember-mid-ranged-70"} and post["player"]["position"]==pre["player"]["position"]
        close(damage[0]["amount"],66 if purchased else 54)
        assert len(heals)==int(purchased)
        if purchased:close(heals[0]["amount"],7.92);assert heals[0]["tick"]==1357
        close(post["player"]["health"]-pre["player"]["health"],(7.92 if purchased else 0)+2/30)
        p.wait_for_function("v=>window.r140Text.some(t=>t.s===v&&t.c==='#ffe6a0')",arg=str(66 if purchased else 54),timeout=5000)
        texts=p.evaluate("window.r140Text")
        assert all(not t["s"].startswith("+") for t in texts)
        assert any(d["label"]==str(66 if purchased else 54) and d["direction"]=="outgoing" for d in post["damagePopups"])
        assert all("回复" not in x for x in p.locator(".event-feed").all_inner_texts())
        cue=p.get_by_test_id("player-last-heal");health=p.locator(".hero-status .status-bar").first
        def checkcue(amount):
            expect(cue).to_be_visible();close(float(cue.get_attribute("data-amount")),amount)
            assert cue.inner_text()=="+"+str(math.floor(amount+.5))
            expect(cue).to_have_attribute("title",f"最近实际回复 {float(f'{amount:.2f}'):g} 生命");expect(cue).to_have_attribute("aria-label",f"最近实际回复 {float(f'{amount:.2f}'):g} 生命")
            native=snap()["player"];expect(health.locator("b")).to_have_text(f'{math.ceil(native["health"])} / {math.floor(native["stats"]["maxHealth"]+.5)}')
            ratio=100*native["health"]/native["stats"]["maxHealth"]
            serialized=health.locator(":scope > span").evaluate("""(e,r)=>{const expected=document.createElement('span');expected.style.width=String(r)+'%';return {actual:e.style.width,expected:expected.style.width,raw:r}}""",ratio)
            print("R140_WIDTH_SERIALIZATION "+json.dumps({"viewport":p.viewport_size,"smooth":smooth,"tick":snap()["tick"],**serialized}),flush=True)
            assert serialized["actual"]==serialized["expected"] and serialized["raw"]==ratio,serialized
        def geometry():
            return health.evaluate("""e=>{const R=x=>{const b=x.getBoundingClientRect();return {left:b.left,right:b.right,top:b.top,bottom:b.bottom}};const T=x=>{const r=document.createRange();r.selectNodeContents(x);return R(r)};const bar=R(e),hp=T(e.querySelector('b')),heal=T(e.querySelector('small'));const inside=q=>q.left>=bar.left-0.25&&q.right<=bar.right+0.25&&q.top>=bar.top-0.25&&q.bottom<=bar.bottom+0.25;return {bar,hp,heal,inside:inside(hp)&&inside(heal),overlap:Math.max(0,Math.min(hp.right,heal.right)-Math.max(hp.left,heal.left))*Math.max(0,Math.min(hp.bottom,heal.bottom)-Math.max(hp.top,heal.top)),controls:[...document.querySelectorAll('.quick-controls button,.ability-row button,.command-hint button,.shop-button,[data-testid=scoreboard-toggle],[data-testid=minimap]')].map(x=>{const b=R(x);return {id:x.dataset.testid||x.textContent.trim(),hit:x.contains(document.elementFromPoint((b.left+b.right)/2,(b.top+b.bottom)/2))}})}}""")
        geo=[];lifecycle={}
        if baseline or not purchased:
            expect(cue).to_have_count(0)
            assert "回复" not in p.locator(".hero-status").inner_text()
        else:
            checkcue(7.92);frozen=snap()
            for sw,sh in [(w,h),(320,720),(390,550),(684,768),(1368,500),(w,h)]:
                p.set_viewport_size({"width":sw,"height":sh});p.wait_for_timeout(140)
                checkcue(7.92);g=geometry();assert g["inside"] and g["overlap"]<.01 and all(x["hit"] for x in g["controls"]),g
                after=snap();assert all(after[k]==frozen[k] for k in ("tick","player","order","timeScale"))
                geo.append({"size":[sw,sh],**g})
            p.wait_for_timeout(300);checkcue(7.92);assert snap()["tick"]==1357
            if treatment=="expiry":
                p.get_by_test_id("stop-command").tap();assert snap()["order"]=={"type":"idle"}
                ev=tick(1392);assert not [x for x in ev if x["type"]=="heal" and x["targetId"]==OWN];assert snap()["player"]["alive"];checkcue(7.92)
                ev=tick(1394);assert not [x for x in ev if x["type"]=="heal" and x["targetId"]==OWN];assert snap()["player"]["alive"];expect(cue).to_have_count(0)
                lifecycle={"expiryAlive":True,"lastVisibleTick":1392,"clearedTick":1394,"noLaterHeal":True}
            elif treatment=="death":
                ev=tick(1654);ownheals=[x for x in ev if x["type"]=="heal" and x["targetId"]==OWN];assert ownheals and ownheals[-1]["tick"]==1654
                close(ownheals[-1]["amount"],7.071428571428571);checkcue(ownheals[-1]["amount"])
                ev=tick(1661);assert any(x["type"]=="death" and x["entityId"]==OWN for x in ev) and not snap()["player"]["alive"]
                expect(cue).to_have_count(0)
                s=p.evaluate("""()=>{const b=window.__TRILANE_TEST__;for(let i=0;i<1800;i++){b.advanceSeconds(1/30,true);const s=b.snapshot();if(s.player.alive)return s}return null}""");assert s and s["player"]["alive"]
                expect(cue).to_have_count(0);lifecycle={"latestHealTick":1654,"amount":ownheals[-1]["amount"],"deathTick":1661,"respawnTick":s["tick"]}
            else:
                p.get_by_role("button",name="打开操作说明").tap();p.get_by_test_id("match-exit-request").tap();p.get_by_test_id("match-exit-confirm").tap()
                expect(p.get_by_test_id("start-game")).to_be_visible();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
                p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续");expect(cue).to_have_count(0)
                lifecycle={"resetWhileReceiptActive":True,"newSeed":snap()["seed"]}
        assert not errors,errors
        expect(cv).to_be_visible();assert not errors,errors
        print("R140_RESULT "+json.dumps({"viewport":[w,h],"smooth":smooth,"purchase":purchased,"tick":1357,"preHealth":pre["player"]["health"],"postHealth":post["player"]["health"],"attack":attacks[0],"damage":damage[0],"heals":heals,"nativeRegen":2/30,"fullControl":fullcontrol,"nativeDamagePopup":[x for x in post["damagePopups"] if x["direction"]=="outgoing"],"renderedText":texts[-30:],"heroHud":p.locator(".hero-status").inner_text(),"eventFeed":p.locator(".event-feed").inner_text(),"baseline":baseline,"treatment":treatment,"noPositiveHealText":baseline or not purchased,"cueGeometry":geo,"lifecycle":lifecycle},ensure_ascii=False),flush=True)
    finally:ctx.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");args=a.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in SIZES:
                for purchased,treatment in ([(True,"death"),(False,"control")] if args.baseline else [(True,"death"),(False,"control"),(True,"expiry"),(True,"reset")]):scenario(b,args.url,w,h,args.smooth,purchased,args.baseline,treatment)
        finally:b.close()
if __name__=="__main__":main()

"""Actual pending meteors: own and natural allied/hostile cast colours, unchanged native hits."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(browser,url,w,h,smooth,baseline,which):
    p=browser.new_page(viewport={"width":1368,"height":912},device_scale_factor=2,has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap()
        p.get_by_test_id("hero-arcanist").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");warning=p.get_by_test_id("player-meteor-warning")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def advance(n):return p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",n)
        def pan(pos):
            box=mm.bounding_box();xy=[box["x"]+box["width"]*pos["x"]/3200,box["y"]+box["height"]*pos["y"]/2200]
            assert mm.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy),xy
            p.mouse.click(*xy);p.wait_for_timeout(180)
        def screen(pos):
            b=c.bounding_box();s=snap();return [b["x"]+b["width"]/2+pos["x"]-s["camera"]["x"],b["y"]+b["height"]/2+pos["y"]-s["camera"]["y"]]
        def pixels(pos):
            point=screen(pos)
            return c.evaluate("""(cv,[p,rad])=>{
              const box=cv.getBoundingClientRect(),sx=cv.width/box.width,sy=cv.height/box.height,ctx=cv.getContext('2d');
              const x=p[0]-box.left,y=p[1]-box.top,l=Math.max(0,Math.floor((x-rad-22)*sx)),t=Math.max(0,Math.floor((y-rad-22)*sy)),r=Math.min(cv.width,Math.ceil((x+rad+22)*sx)),b=Math.min(cv.height,Math.ceil((y+rad+22)*sy));
              const im=ctx.getImageData(l,t,r-l,b-t),out={scale:sx,red:0,green:0,redControl:0,greenControl:0,sampled:0,hist:{},controlHist:{},maxWarm:[],maxCool:[]};
              for(let iy=0;iy<im.height;iy++)for(let ix=0;ix<im.width;ix++){
                const dx=(l+ix+.5)/sx-x,dy=(t+iy+.5)/sy-y,dist=Math.hypot(dx,dy),angle=Math.atan2(dy,dx);
                if(Math.abs(Math.cos(angle))>.48||dist<rad-18||dist>rad+18)continue;
                const k=(iy*im.width+ix)*4,[R,G,B]=im.data.slice(k,k+3),red=R>155&&R>G+45&&G>B+18,green=G>125&&G>R+38&&G>B+12&&B>80;
                if(Math.abs(dist-rad)<=2.5){out.sampled++;if(red)out.red++;if(green)out.green++;const rgb=[R,G,B].map(v=>Math.floor(v/8)*8).join(",");out.hist[rgb]=(out.hist[rgb]||0)+1;out.maxWarm.push([R-G,R,G,B]);out.maxCool.push([G-R,R,G,B]);}
                if(Math.abs(dist-rad-14)<=2.5||Math.abs(dist-rad+14)<=2.5){if(red)out.redControl++;if(green)out.greenControl++;const rgb=[R,G,B].map(v=>Math.floor(v/8)*8).join(",");out.controlHist[rgb]=(out.controlHist[rgb]||0)+1;}
              }out.hist=Object.entries(out.hist).sort((a,b)=>b[1]-a[1]).slice(0,40);out.controlHist=Object.entries(out.controlHist).sort((a,b)=>b[1]-a[1]).slice(0,40);out.maxWarm.sort((a,b)=>b[0]-a[0]);out.maxCool.sort((a,b)=>b[0]-a[0]);out.maxWarm=out.maxWarm.slice(0,12);out.maxCool=out.maxCool.slice(0,12);return out}""",[point,245])
        initial=snap();player_id=next(r["id"] for t in initial["scoreboard"] for r in t["rows"] if r["isPlayer"])
        assert initial["timeScale"]==.5
        if which=="own":
            me=initial["player"]["position"];pos={"x":me["x"]+150,"y":me["y"]}
            pan(pos);xy=screen(pos);assert c.evaluate("(e,p)=>document.elementFromPoint(...p)===e",xy)
            pre=snap();p.get_by_test_id("ability-R").tap();expect(p.get_by_test_id("targeting-status")).to_contain_text("星陨")
            p.mouse.move(*xy);p.wait_for_timeout(180);aim=snap()["abilityAim"];assert aim and aim["valid"],aim
            p.mouse.click(*xy);p.wait_for_timeout(160);after=snap();assert pre["player"]["mana"]-after["player"]["mana"]==150 and pre["tick"]==after["tick"] and pre["order"]==after["order"]
            v=next(v for v in after["visuals"] if v["kind"]=="area" and abs(v["to"]["x"]-aim["position"]["x"])<.01 and abs(v["to"]["y"]-aim["position"]["y"])<.01)
            event={"heroId":player_id,"position":v["to"],"at":v["start"],"tick":after["tick"],"sourceTeam":"verdant"};assert math.hypot(me["x"]-v["to"]["x"],me["y"]-v["to"]["y"])<270
        else:
            team="verdant" if which=="ally" else "ember"
            event=p.evaluate("""team=>{const b=window.__TRILANE_TEST__;while(b.snapshot().tick<18000&&b.snapshot().status==='playing'){const es=b.advanceSeconds(1/30,true);const e=es.find(x=>x.type==='cast'&&x.heroClass==='arcanist'&&x.slot==='R'&&x.sourceTeam===team);if(e)return e}return null}""",team);assert event,which
            assert event["heroId"]!=player_id and event["sourceTeam"]==team
        pos=event["position"];p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(160);pan(pos)
        old=snap();assert abs(old["tick"]-event["tick"])<=1,(old["tick"],event)
        # Real native fixed game ticks, first 0.7s of already cast pending effect.
        startingPixels=pixels(pos);events=advance(21);assert not any(e["type"]=="abilityImpact" and e["sourceId"]==event["heroId"] and e["position"]==pos for e in events)
        p.wait_for_timeout(150);before=snap();col=pixels(pos);p.wait_for_timeout(180);assert snap()["tick"]==before["tick"] and snap()["order"]==before["order"] and snap()["player"]==before["player"]
        expect(warning).to_have_count(0) if which=="own" else None
        assert col["sampled"]>1000,col
        originalRedGate=col["red"]>100 and col["red"]>col["redControl"]+70
        if which=="enemy":assert originalRedGate,col
        else:
            assert startingPixels["green"]>100 and startingPixels["green"]>startingPixels["greenControl"]+70,startingPixels
            if baseline:
                # Exact published parent actually starts green then turns warm;
                # preserve the original strict orange threshold result separately.
                warm=sum(n for rgb,n in col["hist"] if rgb in ["184,144,96","184,152,96","192,144,96"])
                assert warm>100 and col["green"]<startingPixels["green"]*.2,(warm,startingPixels,col)
            else:assert col["green"]>=100 and col["green"]-col["greenControl"]>=70 and col["red"]<100,col
        print(json.dumps({"stage":"pending","viewport":[w,h],"smooth":smooth,"which":which,"event":event,"startPixels":startingPixels,"pixels":col,"originalRedGate":originalRedGate},ensure_ascii=False),flush=True)
        impact=None;hits=[]
        for _ in range(15):
            es=advance(1)
            hit=next((e for e in es if e["type"]=="abilityImpact" and e["sourceId"]==event["heroId"] and e["position"]==pos),None)
            if hit:
                impact=hit;hits=[e for e in es if e["type"]=="damage" and e["sourceId"]==event["heroId"] and e["tick"]==hit["tick"]];break
        assert impact and impact["sourceTeam"]==event["sourceTeam"] and impact["radius"]==245 and abs(impact["at"]-event["at"]-1)<.04,(impact,event)
        if which=="own":assert not any(e["targetId"]==player_id for e in hits),hits
        if which=="ally":
            assert event["heroId"]=="hero-verdant-5-5" and event["tick"]==410 and impact["tick"]==441
            assert [e["targetId"] for e in hits]==["hero-ember-4-9","hero-ember-5-10","creep-ember-bottom-melee-45","creep-ember-bottom-melee-46","creep-ember-bottom-melee-47"],hits
        if which=="enemy":
            assert event["heroId"]=="hero-ember-2-7" and event["tick"]==419 and impact["tick"]==450
            assert [e["targetId"] for e in hits]==["hero-verdant-2-2","hero-verdant-3-3","creep-verdant-top-melee-25","creep-verdant-top-melee-26","creep-verdant-top-melee-27","creep-verdant-top-ranged-28"],hits
        if which!="own":assert all(abs(e["amount"]-284.622)<1e-6 for e in hits),hits
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"which":which,"source":event["heroId"],"team":event["sourceTeam"],"castTick":event["tick"],"point":pos,"pixels":col,"originalRedGate":originalRedGate,"actualImpactTick":impact["tick"],"actualDamage":hits,"unchangedDuringPause":True}
    finally:p.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for which in ["own","ally","enemy"]:print(json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline,which),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()

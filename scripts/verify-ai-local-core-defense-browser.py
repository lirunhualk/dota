"""Actual browser-start seed's first natural late-game local core interception.
No state injection: only the existing native time-advance bridge is used."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        first=page.evaluate("window.__TRILANE_TEST__.snapshot()")
        # The actual UI starts with a few elapsed frames before pause. Keep
        # that genuine state rather than assuming a separately simulated tick.
        page.evaluate("window.__TRILANE_TEST__.advanceSeconds(Math.max(0,720-window.__TRILANE_TEST__.snapshot().time))")
        result=None
        scan="""()=>{
          const bridge=window.__TRILANE_TEST__;
          const distance=(a,b)=>Math.hypot(a.position.x-b.position.x,a.position.y-b.position.y);
          function pairs(s){
            return s.aiTactics.flatMap(d=>{
              if(!d.alive)return [];
              const core=s.coreTactics.find(c=>c.team===d.team&&c.alive&&!c.shielded);
              if(!core)return [];
              return s.aiTactics.filter(a=>a.alive&&a.team!==d.team&&a.order.type==='attack'&&a.order.targetId===core.id&&
                distance(d,a)<=d.attackRange+d.radius+a.radius&&distance(a,core)<=a.attackRange+a.radius+core.radius).map(a=>({d,a,core}));
            });
          }
          for(let i=0;i<100;i++){
            const before=bridge.snapshot();
            if(before.status!=='playing'||before.time>=1200)return {finished:true,time:before.time,status:before.status};
            const eligible=pairs(before),seconds=Math.min(eligible.length?1/30:.2,1200-before.time);
            const events=bridge.advanceSeconds(seconds,true)||[],after=bridge.snapshot();
            if(after.tick!==before.tick+1)continue;
            for(const {d,a,core} of eligible){
              const defender=after.aiTactics.find(h=>h.id===d.id),attacker=after.aiTactics.find(h=>h.id===a.id);
              if(!defender||!attacker||defender.state!=='defend-core'||defender.order.type!=='hold'||defender.order.targetId!==a.id)continue;
              if(defender.position.x!==d.position.x||defender.position.y!==d.position.y)continue;
              const damage=events.find(e=>e.type==='damage'&&e.tick===after.tick&&e.sourceId===d.id&&e.targetId===a.id&&e.amount>0);
              const attack=events.find(e=>e.type==='attack'&&e.tick===after.tick&&e.sourceId===d.id&&e.targetId===a.id);
              if(damage&&attack&&attacker.health<a.health&&defender.heroDamage>d.heroDamage){
                return {found:true,tick:after.tick,time:after.time,damage,attack,defender,attacker,core,beforeDefender:d,beforeAttacker:a,beforeOrder:before.order,afterOrder:after.order,timeScale:after.timeScale};
              }
            }
          }
          return {finished:false,time:bridge.snapshot().time};
        }"""
        # Each call is a bounded batch of native advances, not a fabricated
        # state or a random seed search. Failure to expose before 1200 fails.
        for _ in range(150):
            observed=page.evaluate(scan)
            if observed.get("found"):
                result=observed;break
            if observed.get("finished"):break
        assert result,("no actual natural one-tick defense and hit before 1200s",observed,first["tick"])
        d=result["beforeDefender"];a=result["beforeAttacker"];core=result["core"];after_d=result["defender"];after_a=result["attacker"]
        def near(x,y):return math.hypot(x["position"]["x"]-y["position"]["x"],x["position"]["y"]-y["position"]["y"])
        assert d["alive"] and a["alive"] and core["alive"] and not core["shielded"]
        assert a["order"]=={"type":"attack","targetId":core["id"]}
        assert near(d,a)<=d["attackRange"]+d["radius"]+a["radius"] and near(a,core)<=a["attackRange"]+a["radius"]+core["radius"]
        assert after_d["state"]=="defend-core" and after_d["order"]=={"type":"hold","targetId":a["id"]}
        assert after_d["position"]==d["position"] and after_a["health"]<a["health"]
        assert result["damage"]["sourceId"]==d["id"] and result["damage"]["targetId"]==a["id"] and result["damage"]["amount"]>0
        assert result["attack"]["tick"]==result["damage"]["tick"]==result["tick"]
        assert result["beforeOrder"]==result["afterOrder"] and result["timeScale"]==.5
        assert 720<=result["time"]<=1200 and not errors,errors
        return {"viewport":[w,h],"tick":result["tick"],"naturalGameSeconds":result["time"],"actualDefender":d["id"],"actualAttacker":a["id"],"ownCore":core["id"],"actualDefenseDamage":result["damage"]["amount"],"holdNoChase":True,"playerOrderUnchanged":True,"pageErrors":errors}
    finally:page.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            results=[]
            for w,h in [(1368,912),(1024,768)]:
                row=scenario(b,a.url,w,h);print(json.dumps(row),flush=True);results.append(row)
            print(json.dumps({"chromium":b.version,"results":results},indent=2))
        finally:b.close()
if __name__=="__main__":main()

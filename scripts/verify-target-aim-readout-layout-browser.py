"""Actual natural visible target readout and aiming-cue painted-text layout."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
SIZES=[(1368,912),(1024,768),(684,650),(600,720),(390,844),(320,720),(320,500)]
def geometry(p,panel,banner,baseline,w,h,rows,label,with_aim):
    expect(panel).to_be_visible()
    if with_aim:expect(banner).to_be_visible()
    else:expect(banner).to_have_count(0)
    g=p.evaluate("""() => {
      const panel=document.querySelector('[data-testid=target-inspection]'),banner=document.querySelector('[data-testid=targeting-status]'),canvas=document.querySelector('[data-testid=battle-canvas]');
      const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}};
      const intersect=(a,b)=>Math.max(0,Math.min(a.right,b.right)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y));
      let hits=[],textRects=[],walker=document.createTreeWalker(panel,NodeFilter.SHOW_TEXT);
      for(let n=walker.nextNode();n;n=walker.nextNode()){
        if(!n.textContent.trim()||!n.parentElement.checkVisibility())continue;
        const range=document.createRange();range.selectNodeContents(n);
        for(const r of range.getClientRects()){
          const tr={x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom};if(tr.w<=0||tr.h<=0)continue;
          textRects.push({text:n.textContent.trim(),rect:tr});
          if(banner){const area=intersect(tr,rect(banner));if(area>0.05)hits.push({text:n.textContent.trim(),area,rect:tr})}
        }
      }
      const bannerText=[];if(banner){const bw=document.createTreeWalker(banner,NodeFilter.SHOW_TEXT);for(let n=bw.nextNode();n;n=bw.nextNode()){if(!n.textContent.trim()||!n.parentElement.checkVisibility())continue;const range=document.createRange();range.selectNodeContents(n);for(const r of range.getClientRects())if(r.width>0&&r.height>0)bannerText.push({text:n.textContent.trim(),rect:{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}})}}
      const neighbors=[['feed',document.querySelector('.event-feed')],['danger',document.querySelector('[data-testid=tower-threat-alert]')],['map',document.querySelector('[data-testid=minimap]')],['effects',document.querySelector('.player-effects')],['pause',document.querySelector('.pause-banner')]].filter(([id,e])=>e&&e.checkVisibility()&&e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0).map(([id,e])=>{const text=[];const tw=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);for(let n=tw.nextNode();n;n=tw.nextNode()){if(!n.textContent.trim()||!n.parentElement.checkVisibility())continue;const range=document.createRange();range.selectNodeContents(n);for(const r of range.getClientRects())if(r.width>0&&r.height>0){const tr={x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom};text.push({text:n.textContent.trim(),area:banner?intersect(rect(banner),tr):0,rect:tr})}}return {id,rect:rect(e),overlap:banner?intersect(rect(banner),rect(e)):0,textArea:text.reduce((a,b)=>a+b.area,0),text}});
      const selectors=['pause-toggle','speed-toggle','pointer-lock-toggle','recenter-hero','focus-attack-target','scoreboard-toggle','ability-Q','ability-W','ability-E','ability-R','attack-move-toggle','move-target-toggle','hold-position','stop-command','shop-toggle'];
      const buttons=selectors.map(id=>document.querySelector('[data-testid='+id+']')).concat(document.querySelector('[aria-label="打开操作说明"]')).filter(Boolean);
      const controls=buttons.map(e=>{const r=rect(e),hit=document.elementFromPoint(r.x+r.w/2,r.y+r.h/2);return {id:e.dataset.testid||'help',rect:r,hit:hit===e||e.contains(hit),panelOverlap:intersect(r,rect(panel)),aimOverlap:banner?intersect(r,rect(banner)):0}});
      return {panel:rect(panel),banner:banner?rect(banner):null,textRects,hits,area:hits.reduce((a,b)=>a+b.area,0),bannerStyle:banner?{bg:getComputedStyle(banner).backgroundColor,z:getComputedStyle(banner).zIndex,pointer:getComputedStyle(banner).pointerEvents}:null,panelPointer:getComputedStyle(panel).pointerEvents,bannerText,neighbors,panelBannerOverlap:banner?intersect(rect(panel),rect(banner)):0,controls,window:[innerWidth,innerHeight],canvas:{w:canvas.width,h:canvas.height}}
    }""")
    assert g['panelPointer']=='none' and (not with_aim or g['bannerStyle']['pointer']=='none')
    assert len(g['textRects'])>=4 and len(g['controls'])==16
    assert all(c['hit'] for c in g['controls']),g['controls']
    if baseline:
        if with_aim and w<=684:assert g['area']>100,(label,g)
        else:assert g['area']<.1,(label,g)
        if with_aim and w>1200:assert next(n for n in g['neighbors'] if n['id']=='pause')['textArea']>100,(label,g)
    else:
        assert g['area']<.1 and g['panelBannerOverlap']<.1,(label,g)
        if with_aim:
            b=g['banner'];assert all(t['rect']['x']>=b['x']-.5 and t['rect']['right']<=b['right']+.5 and t['rect']['y']>=b['y']-.5 and t['rect']['bottom']<=b['bottom']+.5 for t in g['bannerText']),(label,b,g['bannerText'])
            assert len(g['bannerText'])>=2 and b['x']>=-.2 and b['y']>=-.2 and b['right']<=w+.2 and b['bottom']<=h+.2,(label,b)
            assert all(n['overlap']<.1 for n in g['neighbors']),(label,g['neighbors'])
        assert all(c['panelOverlap']<.1 and c['aimOverlap']<.1 for c in g['controls']),(label,g['controls'])
        r=g['panel'];assert r['x']>=0 and r['y']>=0 and r['right']<=w+1 and r['bottom']<=h+1,(label,r)
    rows.append({'label':label,'target':panel.get_attribute('data-target-id'),'geometry':g})

def scenario(browser,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={'width':1368,'height':912},device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').click();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-arcanist').click();p.get_by_test_id('start-game').click()
        p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.pointerLocked');p.keyboard.press('p');expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        p.keyboard.press('Escape');p.wait_for_function('document.pointerLockElement===null&&!window.__TRILANE_TEST__.snapshot().pointerLocked')
        cv=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');panel=p.get_by_test_id('target-inspection');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def advance(tick):
            old=snap()['tick'];assert old<=tick
            if old<tick:p.evaluate('n=>window.__TRILANE_TEST__.advanceSeconds(n/30)',tick-old)
            assert snap()['tick']==tick
        def mapclick(x,y,button='left',integer=False):
            b=mm.bounding_box();px=x/3200*b['width'];py=y/2200*b['height']
            if integer:px=math.floor(px+.5);py=math.floor(py+.5)
            xy=(b['x']+px,b['y']+py);assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.click(*xy,button=button);p.wait_for_timeout(140)
        def hover(x,y):
            c=snap()['camera'];r=cv.bounding_box();xy=(r['x']+r['width']/2+x-c['x'],r['y']+r['height']/2+y-c['y'])
            assert cv.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),(xy,c)
            p.mouse.move(*xy);p.wait_for_timeout(170);return xy
        def aim(key,label):
            cv.focus();p.keyboard.press(key);expect(banner).to_contain_text(label);p.wait_for_timeout(180)
        def cancel(xy):
            before=snap();p.mouse.click(*xy,button='right');expect(banner).to_have_count(0);assert snap()['order']==before['order'] and snap()['player']==before['player']
        def target(id):expect(panel).to_have_attribute('data-target-id',id)
        rows=[]
        advance(30);b=mm.bounding_box();assert (b['width'],b['height'])==(204,142),b
        mapclick(1460,1160,button='right',integer=True);o=snap()['order'];assert o['type']=='move' and abs(o['destination']['x']-1458.8235294117646)<1e-6 and abs(o['destination']['y']-1161.9718309859154)<1e-6
        advance(45);p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(180)
        assert cv.evaluate('(e,cap)=>e.width===Math.round(e.getBoundingClientRect().width*cap)&&window.devicePixelRatio===2',1.35 if smooth else 2)
        noInspectionWideTop=None
        if w>1200:
            mapclick(1000,1800);empty=hover(1000,1800);expect(panel).to_have_count(0);aim('a','攻击移动 A');expect(panel).to_have_count(0)
            noInspectionWideTop=banner.bounding_box()['y'];assert abs(noInspectionWideTop-106)<.2,noInspectionWideTop;cancel(empty)
        mapclick(2588,397);xy=hover(2588,397);target('tower-ember-top-t2-19');geometry(p,panel,banner,baseline,w,h,rows,'ordinary-hover',False)
        aim('a','攻击移动 A');target('tower-ember-top-t2-19');geometry(p,panel,banner,baseline,w,h,rows,'A-hover',True);cancel(xy)
        aim('w','霜冻领域');target('tower-ember-top-t2-19');geometry(p,panel,banner,baseline,w,h,rows,'W-ground-hover',True);cancel(xy)
        aim('q','奥术弹');v=snap()['abilityAim'];assert v['targetId']=='creep-ember-top-melee-37' and not v['valid'] and v['reason']=='目标超出施法距离',v
        target(v['targetId']);expect(p.get_by_test_id('unit-skill-target-readiness')).to_contain_text('目标超出施法距离');geometry(p,panel,banner,baseline,w,h,rows,'Q-invalid',True)
        before=snap();p.mouse.click(*xy);p.wait_for_timeout(180);assert snap()['player']['mana']==before['player']['mana'] and snap()['order']==before['order'];expect(banner).to_be_visible();cancel(xy)
        advance(255);mapclick(1956,953);xy=hover(1956,953);expect(panel).to_have_count(0);aim('q','奥术弹')
        v=snap()['abilityAim'];assert v['valid'] and v['targetId']=='creep-ember-mid-melee-41',v
        target(v['targetId']);expect(p.get_by_test_id('unit-skill-target-readiness')).to_contain_text('可施放');geometry(p,panel,banner,baseline,w,h,rows,'Q-valid',True)
        before=snap();p.mouse.click(*xy);p.wait_for_timeout(180);after=snap()
        assert before['player']['mana']-after['player']['mana']==65 and before['order']==after['order'] and before['tick']==after['tick']
        expect(banner).to_have_count(0);hits=[d for d in after['damagePopups'] if d['targetId']==v['targetId'] and d['direction']=='outgoing'];assert hits and hits[-1]['amount']>0
        assert not errors,errors
        return {'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','baseline':baseline,'cases':rows,'noInspectionWideTop':noInspectionWideTop,'actualQMana':65,'actualDamage':hits[-1]['amount'],'pageErrors':errors}
    finally:ctx.close()
def tower_scenario(browser,url,w,h,smooth,baseline):
    ctx=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=2)
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').click();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').click();p.get_by_test_id('start-game').click()
        p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.pointerLocked');p.keyboard.press('p');expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        p.keyboard.press('Escape');p.wait_for_function('document.pointerLockElement===null&&!window.__TRILANE_TEST__.snapshot().pointerLocked')
        cv=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');panel=p.get_by_test_id('target-inspection');banner=p.get_by_test_id('targeting-status');warning=p.get_by_test_id('tower-threat-alert')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def mapclick(x,y):
            box=mm.bounding_box();xy=(box['x']+box['width']*x/3200,box['y']+box['height']*y/2200);assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy;p.mouse.click(*xy);p.wait_for_timeout(140)
        cv.focus();p.keyboard.press('m');expect(banner).to_contain_text('强制移动 M');mapclick(2080,815);assert snap()['order']['type']=='move'
        for _ in range(100):
            p.evaluate('window.__TRILANE_TEST__.advanceSeconds(.25)')
            assert snap()['player']['alive'];p.wait_for_timeout(60)
            if warning.is_visible():break
        expect(warning).to_contain_text('敌塔已锁定你')
        s=snap();targets=[t for t in s['towerTactics'] if t['team']=='ember' and t['alive'] and t['targetId']=='hero-verdant-1-1' and math.hypot(t['position']['x']-s['player']['position']['x'],t['position']['y']-s['player']['position']['y'])<=t['attackRange']+26]
        assert targets, s['player'];tower=targets[0];cv.focus();p.keyboard.press('s');assert snap()['order']['type']=='idle'
        before=snap();p.keyboard.press('r');p.wait_for_timeout(140);after=snap();assert before['player']['mana']-after['player']['mana']==110 and any(x['type']=='attack-speed' for x in after['player']['statuses'])
        expect(p.locator('.player-effect').filter(has_text='攻速')).to_be_visible()
        mapclick(tower['position']['x']-50,tower['position']['y']);cam=snap()['camera'];r=cv.bounding_box();xy=(r['x']+r['width']/2+tower['position']['x']-cam['x'],r['y']+r['height']/2+tower['position']['y']-cam['y'])
        assert cv.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy;p.mouse.move(*xy);p.wait_for_timeout(170);expect(panel).to_have_attribute('data-target-id',tower['id'])
        frozen=snap();rows=[]
        for key,label in [('a','攻击移动 A'),('q','贯风箭')]:
            cv.focus();p.keyboard.press(key);expect(banner).to_contain_text(label);p.wait_for_timeout(170);expect(panel).to_have_attribute('data-target-id',tower['id'])
            expect(warning).to_contain_text('敌塔已锁定你');geometry(p,panel,banner,baseline,w,h,rows,'tower-'+key,True)
            p.mouse.click(*xy,button='right');expect(banner).to_have_count(0);current=snap();assert all(current[k]==frozen[k] for k in ('tick','player','order','camera','timeScale'))
        activeWideTop=None
        if w>1200:
            cv.focus();p.keyboard.press('a');expect(banner).to_contain_text('攻击移动 A');expect(panel).to_have_attribute('data-target-id',tower['id'])
            p.keyboard.press('p');expect(p.locator('.pause-banner')).to_have_count(0);expect(panel).to_have_attribute('data-target-id',tower['id']);p.wait_for_timeout(100)
            activeWideTop=banner.bounding_box()['y'];assert abs(activeWideTop-106)<.2,activeWideTop
            p.keyboard.press('p');expect(p.locator('.pause-banner')).to_be_visible();p.mouse.click(*xy,button='right');expect(banner).to_have_count(0)
        assert not errors,errors
        return {'viewport':[w,h],'quality':'smooth' if smooth else 'crisp','baseline':baseline,'activeWideTop':activeWideTop,'towerCases':rows,'actualTower':tower['id'],'actualRmana':110,'nativeTick':frozen['tick'],'pageErrors':errors}
    finally:ctx.close()
def main():
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--chromium',required=True);p.add_argument('--baseline',action='store_true');p.add_argument('--smooth',action='store_true');p.add_argument('--tower-only',action='store_true');a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in SIZES:
                if not a.tower_only:print(json.dumps(scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
                print(json.dumps(tower_scenario(b,a.url,w,h,a.smooth,a.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=='__main__':main()

"""Read actual native death/respawn visibility and neighboring painted text."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
PARENT_SIZES=[(1368,912),(1024,768),(684,650),(600,720),(390,844),(320,720),(320,500)]
SIZES=PARENT_SIZES+[(601,650),(720,650),(721,650),(1200,650),(1201,650),(684,500),(1368,500)]
def geometry(p,w,h,label,baseline):
    g=p.evaluate("""() => {
      const banner=document.querySelector('[data-testid=respawn-status]');
      const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}};
      const overlap=(a,b)=>Math.max(0,Math.min(a.right,b.right)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y));
      const text=e=>{const rs=[];const walker=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);for(let n=walker.nextNode();n;n=walker.nextNode()){if(!n.textContent.trim()||!n.parentElement.checkVisibility())continue;const range=document.createRange();range.selectNodeContents(n);for(const r of range.getClientRects())if(r.width&&r.height)rs.push({text:n.textContent.trim(),rect:{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}})}return rs};
      const br=rect(banner),bt=text(banner);
      const neighbors=[['feed','.event-feed'],['pause','.pause-banner'],['danger','[data-testid=tower-threat-alert]'],['effects','.player-effects'],['map','[data-testid=minimap]'],['inspection','[data-testid=target-inspection]'],['toast','.toast']].flatMap(([id,sel])=>{const e=document.querySelector(sel);if(!e||!e.checkVisibility())return [];const r=rect(e);return [{id,rect:r,z:getComputedStyle(e).zIndex,bg:getComputedStyle(e).backgroundColor,text:text(e).map(t=>({...t,covered:overlap(t.rect,br)})),bannerCovered:bt.reduce((v,t)=>v+overlap(t.rect,r),0)}]});
      const ids=['pause-toggle','speed-toggle','pointer-lock-toggle','recenter-hero','focus-attack-target','scoreboard-toggle','ability-Q','ability-W','ability-E','ability-R','attack-move-toggle','move-target-toggle','hold-position','stop-command','shop-toggle'];
      const controls=ids.map(id=>document.querySelector('[data-testid='+id+']')).concat(document.querySelector('[aria-label="打开操作说明"]')).filter(Boolean).map(e=>{const r=rect(e),hit=document.elementFromPoint(r.x+r.w/2,r.y+r.h/2);return {id:e.dataset.testid||'help',rect:r,hit:hit===e||e.contains(hit),overlap:overlap(r,br)}});
      return {banner:br,text:bt,neighbors,controls,z:getComputedStyle(banner).zIndex,bg:getComputedStyle(banner).backgroundColor,pointer:getComputedStyle(banner).pointerEvents,font:getComputedStyle(banner).fontSize}
    }""")
    assert g['pointer']=='none' and len(g['controls'])==16 and g['text'],g
    b=g['banner'];assert all(c['hit'] for c in g['controls']),g['controls']
    assert b['x']>=0 and b['y']>=0 and b['right']<=w+.2 and b['bottom']<=h+.2,b
    assert all(t['rect']['x']>=b['x']-.5 and t['rect']['right']<=b['right']+.5 and t['rect']['y']>=b['y']-.5 and t['rect']['bottom']<=b['bottom']+.5 for t in g['text']),g['text']
    if baseline:
        if w>600 and label=='paused-dead':assert any(n['id']=='pause' and sum(t['covered'] for t in n['text'])>100 for n in g['neighbors']),g
        if w==684:assert sum(c['overlap'] for c in g['controls'])>1000,g
    else:
        assert all(c['overlap']<.1 for c in g['controls']),g['controls']
        assert all(n['bannerCovered']<.1 and all(t['covered']<.1 for t in n['text']) for n in g['neighbors']),g['neighbors']
        expected=126 if 600<w<=1200 or (w>1200 and label=='paused-dead') else 106
        assert abs(b['y']-expected)<.2,(w,label,b)
    print(json.dumps({'viewport':[w,h],'state':label,'geometry':g},ensure_ascii=False),flush=True)
    return g
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={'width':1368,'height':912},device_scale_factor=2);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').click();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').click();p.get_by_test_id('start-game').click();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.pointerLocked')
        p.keyboard.press('p');expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        p.keyboard.press('Escape');p.wait_for_function('document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        mm=p.get_by_test_id('minimap');box=mm.bounding_box();xy=(box['x']+box['width']*2080/3200,box['y']+box['height']*815/2200)
        p.mouse.click(*xy,button='right');p.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
        for _ in range(160):
            p.evaluate('window.__TRILANE_TEST__.advanceSeconds(.5)')
            if not snap()['player']['alive']:break
        s=snap();assert not s['player']['alive'] and s['playerDeathSource'] and s['playerDeathSource']!='来源不明',s
        status=p.get_by_test_id('respawn-status');expect(status).to_contain_text('最后一击：'+s['playerDeathSource'])
        p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(160)
        c=p.get_by_test_id('battle-canvas');assert c.evaluate('(e,cap)=>e.width===Math.round(e.getBoundingClientRect().width*cap)&&window.devicePixelRatio===2',1.35 if smooth else 2)
        assert snap()['tick']==s['tick'];geometry(p,w,h,'paused-dead',baseline)
        c.focus();p.keyboard.press('p');expect(p.locator('.pause-banner')).to_have_count(0);p.wait_for_timeout(180)
        assert not snap()['player']['alive'];expect(status).to_contain_text('最后一击：'+s['playerDeathSource']);geometry(p,w,h,'live-dead',baseline)
        c.focus();p.keyboard.press('p');expect(p.locator('.pause-banner')).to_be_visible()
        for _ in range(60):
            p.evaluate('window.__TRILANE_TEST__.advanceSeconds(.5)')
            if snap()['player']['alive']:break
        assert snap()['player']['alive'] and snap()['playerDeathSource'] is None;expect(status).to_have_count(0)
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'actualDeathTick':s['tick'],'actualSource':s['playerDeathSource'],'nativeRespawnTick':snap()['tick'],'cleared':True,'pageErrors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in PARENT_SIZES if a.baseline else SIZES:scenario(b,a.url,w,h,a.smooth,a.baseline)
        finally:b.close()
